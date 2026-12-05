"""Linux native event fixtures use only generated disposable directories."""
import errno
import os
import select
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index import linux_events as events
from goreecloud_index.reconcile import DirtyRootQueue
from goreecloud_index.scanner import scan_selected
from goreecloud_index.storage import IndexStore


def record(wd, mask, name=b""):
    if name:
        name += b"\0"
        name += b"\0" * (-len(name) % 4)
    return struct.pack("=iIII", wd, mask, 0, len(name)) + name


class DecoderTests(unittest.TestCase):
    def test_deduplicate_and_discard_names_and_overflow(self):
        data = (record(2, events.IN_CREATE, b"private-name") +
                record(1, events.IN_CLOSE_WRITE, b"other-name") +
                record(2, events.IN_DELETE, b"private-name") +
                record(-1, events.IN_Q_OVERFLOW))
        hints = events.decode_hints(data, {1: "/a", 2: "/b"})
        self.assertEqual(hints, events.EventHints(("/a", "/b"), True))
        self.assertNotIn("private-name", repr(hints))

    def test_malformed_or_lost_watch_fails_closed(self):
        for data in (b"x", record(1, events.IN_CREATE, b"name")[:-1],
                     record(7, events.IN_CREATE), record(1, events.IN_IGNORED),
                     record(1, events.IN_MOVE_SELF), record(1, events.IN_UNMOUNT),
                     b"x" * 65537):
            with self.subTest(data=data[:24]), self.assertRaises(events.WatchInvalidated):
                events.decode_hints(data, {1: "/a"})


@unittest.skipUnless(sys.platform == "linux", "Linux inotify required")
class NativeEventTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.a, self.b = self.base / "a", self.base / "b"
        self.a.mkdir()
        self.b.mkdir()
        self.store = IndexStore(self.base / "db" / "index.sqlite3")
        self.store.add_root(self.a)
        self.store.add_root(self.b)

    def wait_hint(self, adapter):
        self.assertTrue(select.select([adapter.fileno()], [], [], 2)[0])
        return adapter.drain()

    def test_native_changes_route_only_selected_root_to_existing_scanner(self):
        now = [0.0]
        queue = DirtyRootQueue((str(self.a),), clock=lambda: now[0])
        with events.RootEventAdapter(self.store, (str(self.a),)) as adapter:
            self.assertFalse(os.get_inheritable(adapter.fileno()))
            self.assertFalse(os.get_blocking(adapter.fileno()))
            (self.b / "other.txt").write_text("synthetic")
            self.assertEqual(adapter.drain(), events.EventHints((), False))
            source = self.a / "selected.txt"
            source.write_text("synthetic")
            hint = self.wait_hint(adapter)
            self.assertEqual(hint.roots, (str(self.a),))
            self.assertFalse(hint.overflow)
            for root in hint.roots:
                self.assertTrue(queue.mark_dirty(root))
            now[0] = 0.5
            batch = queue.take_ready()
            reports = scan_selected(self.store, batch.roots)
            self.assertEqual([r.indexed for r in reports], [1])
            queue.complete(batch)
            self.assertEqual(self.store.count(), 1)
            source.unlink()
            self.assertEqual(self.wait_hint(adapter).roots, (str(self.a),))
        self.assertTrue(adapter.closed)
        adapter.close()
        with self.assertRaises(events.WatchInvalidated):
            adapter.drain()

    def test_revoked_grant_closes_before_read(self):
        with events.RootEventAdapter(self.store, (str(self.a),)) as adapter:
            self.store.remove_root(self.a)
            with patch.object(events.os, "read") as read:
                with self.assertRaises(events.WatchInvalidated):
                    adapter.drain()
                read.assert_not_called()
            self.assertTrue(adapter.closed)

    def test_consent_change_and_root_replacement_close(self):
        with events.RootEventAdapter(self.store, (str(self.a),)) as adapter:
            self.store.set_root_content(self.a, True)
            with self.assertRaises(events.WatchInvalidated):
                adapter.drain()
            self.assertTrue(adapter.closed)
        with events.RootEventAdapter(self.store, (str(self.a),)) as adapter:
            self.a.rename(self.base / "old-a")
            self.a.mkdir()
            with self.assertRaises(events.WatchInvalidated):
                adapter.drain()
            self.assertTrue(adapter.closed)

    def test_unknown_selection_rejected_before_open_and_failure_cleanup(self):
        with patch.object(events, "open_root_directory") as open_dir:
            with self.assertRaises(ValueError):
                events.RootEventAdapter(self.store, (str(self.a), str(self.base / "unknown")))
            open_dir.assert_not_called()
        # Check adapter-owned descriptors rather than the process-wide count:
        # unrelated SQLite connections can be collected during this fixture.
        owned = []
        real = events.open_root_directory
        checked = events._checked

        def capture_init(result):
            value = checked(result)
            if not owned:
                owned.append(value)  # the first checked result is inotify FD
            return value

        def fail_second(path):
            if path == str(self.b):
                raise OSError("synthetic admission failure")
            fd = real(path)
            owned.append(fd)
            return fd

        with patch.object(events, "_checked", side_effect=capture_init), \
                patch.object(events, "open_root_directory", side_effect=fail_second):
            with self.assertRaises(OSError):
                events.RootEventAdapter(self.store, (str(self.a), str(self.b)))
        self.assertEqual(len(owned), 2)
        for fd in owned:
            with self.assertRaises(OSError) as error:
                os.fstat(fd)
            self.assertEqual(error.exception.errno, errno.EBADF)

    def test_nonrecursive_scope_and_self_move(self):
        nested = self.a / "nested"
        nested.mkdir()
        with events.RootEventAdapter(self.store, (str(self.a),)) as adapter:
            (nested / "child.txt").write_text("synthetic")
            self.assertEqual(adapter.drain(), events.EventHints((), False))
            self.a.rename(self.base / "moved")
            with self.assertRaises(events.WatchInvalidated):
                adapter.drain()
            self.assertTrue(adapter.closed)
