"""Opt-in Linux root-directory event adapter, not an automatic indexer.

Uses libc inotify on descriptor-pinned approved roots. Only immediate
children and the root itself are watched; nested edits need later recursive
coverage or reconciliation. Names/cookies are discarded, not logged or used
for file access. Single-owner-thread lifecycle; no worker or scan on import.
"""
from __future__ import annotations

import ctypes
import os
import struct
import sys
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass

from .config import open_root_directory, root_identity
from .reconcile import DirtyRootQueue
from .storage import IndexStore, Root

# Linux UAPI linux/inotify.h. inotify_event is four 32-bit fields.
_EVENT = struct.Struct("=iIII")
IN_MODIFY = 0x00000002
IN_ATTRIB = 0x00000004
IN_CLOSE_WRITE = 0x00000008
IN_MOVED_FROM = 0x00000040
IN_MOVED_TO = 0x00000080
IN_CREATE = 0x00000100
IN_DELETE = 0x00000200
IN_DELETE_SELF = 0x00000400
IN_MOVE_SELF = 0x00000800
IN_UNMOUNT = 0x00002000
IN_Q_OVERFLOW = 0x00004000
IN_IGNORED = 0x00008000
IN_ONLYDIR = 0x01000000
_CHANGES = (IN_MODIFY | IN_ATTRIB | IN_CLOSE_WRITE | IN_MOVED_FROM |
            IN_MOVED_TO | IN_CREATE | IN_DELETE)
_LOST = IN_DELETE_SELF | IN_MOVE_SELF | IN_UNMOUNT | IN_IGNORED
_READ_BYTES = 65536


class WatchInvalidated(RuntimeError):
    """Session closed; caller must explicitly establish fresh coverage."""


@dataclass(frozen=True)
class EventHints:
    roots: tuple[str, ...]
    overflow: bool


def decode_hints(data: bytes, watches: dict[int, str]) -> EventHints:
    """Decode a single bounded kernel read; discard names and cookies."""
    if len(data) > _READ_BYTES:
        raise WatchInvalidated("Oversized filesystem event buffer")
    offset = 0
    dirty: set[str] = set()
    overflow = False
    while offset < len(data):
        if len(data) - offset < _EVENT.size:
            raise WatchInvalidated("Incomplete filesystem event header")
        wd, mask, _cookie, length = _EVENT.unpack_from(data, offset)
        offset += _EVENT.size
        if length % 4 or length > len(data) - offset:
            raise WatchInvalidated("Invalid filesystem event length")
        offset += length
        if mask & IN_Q_OVERFLOW:
            overflow = True
            continue
        if wd not in watches or mask & _LOST:
            raise WatchInvalidated("Filesystem watch coverage changed")
        if mask & _CHANGES:
            dirty.add(watches[wd])
    return EventHints(tuple(p for p in watches.values() if p in dirty), overflow)


def _libc():
    if sys.platform != "linux":
        raise RuntimeError("Native filesystem watch requires Linux")
    lib = ctypes.CDLL(None, use_errno=True)
    try:
        lib.inotify_init1.argtypes = [ctypes.c_int]
        lib.inotify_init1.restype = ctypes.c_int
        lib.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        lib.inotify_add_watch.restype = ctypes.c_int
    except AttributeError as exc:
        raise RuntimeError("Linux inotify API unavailable") from exc
    return lib


def _checked(result: int) -> int:
    if result < 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    return result


def _read_grants(conn) -> dict[str, Root]:
    return {
        row["path"]: Root(row["path"], bool(row["include_content"]),
                          row["device"], row["inode"])
        for row in conn.execute("SELECT path, include_content, device, inode FROM roots")
    }


class RootEventAdapter:
    """Nonblocking watch on 1–16 existing explicit roots, closed on failure.

    Opening and polling recheck the same stored Root grants and actual root
    identities. A grant/identity change closes the entire session. A read
    uses at most 64 KiB. Polling never indexes data; route only returned
    hints to a caller-owned DirtyRootQueue. The scanner remains authoritative.
    There is no atomic external revocation notification; caller must poll or
    close promptly, and must revalidate grants before dispatch.
    """

    def __init__(self, store: IndexStore, roots: Sequence[str]):
        # Reuse the queue's canonical scope validation; never resolve aliases.
        DirtyRootQueue(roots)
        self._store = store
        self._roots = tuple(roots)
        self._fd = -1
        self._watches: dict[int, str] = {}
        self._grants: tuple[Root, ...] = ()
        lib = _libc()
        try:
            # Serialize watch admission with the existing grant writer. No
            # source enumeration or text reads; only open pinned directories.
            with closing(store.connect()) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                registry = _read_grants(conn)
                if any(p not in registry for p in self._roots):
                    raise ValueError("Watch root is not an existing indexed grant")
                self._grants = tuple(registry[p] for p in self._roots)
                self._fd = _checked(lib.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC))
                for grant in self._grants:
                    fd = open_root_directory(grant.path)
                    try:
                        st = os.fstat(fd)
                        if (st.st_dev, st.st_ino) != (grant.device, grant.inode):
                            raise WatchInvalidated("Watch root identity changed")
                        # procfs dereferences the held directory descriptor,
                        # not the potentially replaced original pathname.
                        pinned = f"/proc/self/fd/{fd}"
                        check = os.stat(pinned)
                        if (check.st_dev, check.st_ino) != (st.st_dev, st.st_ino):
                            raise WatchInvalidated("Pinned watch descriptor unavailable")
                        wd = _checked(lib.inotify_add_watch(
                            self._fd, os.fsencode(pinned), _CHANGES | _LOST | IN_ONLYDIR))
                        if wd in self._watches:
                            raise WatchInvalidated("Duplicate watch identity")
                        self._watches[wd] = grant.path
                        if root_identity(grant.path) != (grant.device, grant.inode):
                            raise WatchInvalidated("Watch root moved during admission")
                    finally:
                        os.close(fd)
            self._validate()
        except BaseException:
            self.close()
            raise

    def _validate(self) -> None:
        with closing(self._store.connect()) as conn:
            registry = _read_grants(conn)
        for grant in self._grants:
            if registry.get(grant.path) != grant or not self._store.root_is_current(grant):
                raise WatchInvalidated("Watch grant or root identity changed")

    @property
    def grants(self) -> tuple[Root, ...]:
        """Immutable admitted root snapshot; never grants authority itself."""
        return self._grants

    def validate(self) -> None:
        """Recheck session scope, closing it on failure without reading events."""
        if self.closed:
            raise WatchInvalidated("Filesystem watch is closed")
        try:
            self._validate()
        except BaseException:
            self.close()
            raise

    @property
    def closed(self) -> bool:
        return self._fd < 0

    def fileno(self) -> int:
        if self.closed:
            raise WatchInvalidated("Filesystem watch is closed")
        return self._fd

    def drain(self) -> EventHints:
        """Read at most one nonblocking buffer; close on invalid coverage."""
        if self.closed:
            raise WatchInvalidated("Filesystem watch is closed")
        try:
            self._validate()
            try:
                data = os.read(self._fd, _READ_BYTES)
            except BlockingIOError:
                data = b""
            hints = decode_hints(data, self._watches)
            self._validate()
            return hints
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        if not self.closed:
            fd, self._fd = self._fd, -1
            self._watches.clear()
            os.close(fd)

    def __enter__(self) -> RootEventAdapter:
        if self.closed:
            raise WatchInvalidated("Filesystem watch is closed")
        return self

    def __exit__(self, *_args) -> None:
        self.close()
