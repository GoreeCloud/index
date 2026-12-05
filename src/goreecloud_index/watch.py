"""Explicit, finite foreground reconciliation; no daemon or auto-start."""
from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .linux_events import RootEventAdapter, WatchInvalidated
from .reconcile import DirtyRootQueue
from .scanner import ScanCanceled, scan_root
from .storage import IndexStore

MIN_SECONDS = 2
MAX_SECONDS = 3600
MIN_RECONCILE = 15
MAX_RECONCILE = 3600
POLL_SECONDS = 0.25


@dataclass(frozen=True)
class WatchReport:
    status: str
    completed_batches: int
    completed_root_scans: int
    indexed_entries: int
    overflow_hints: int
    periodic_requests: int


def watch_session(store: IndexStore, roots: Sequence[str], *,
                  seconds: float = 60, reconcile_seconds: float = 60,
                  cancel: Callable[[], bool] | None = None,
                  clock: Callable[[], float] = time.monotonic,
                  sleep: Callable[[float], None] = time.sleep) -> WatchReport:
    """Run a single-owner-thread, finite, explicitly scoped foreground session.

    Initial and periodic full-root reconciliation repairs gaps in nonrecursive
    inotify coverage. Kernel hints are coalesced, never authorize access.
    Strict grant snapshots are checked again in each scan transaction.
    Existing exclusions are read at scan time. Any partial scan or invalid
    coverage stops the session. The duration is cooperative, not a hard
    deadline: filesystem/SQLite calls may block. A canceled current root
    rolls back; already completed roots remain committed. No filenames or
    root paths are emitted in the aggregate report.
    """
    if not math.isfinite(seconds) or not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise ValueError("Watch duration outside permitted range")
    if not math.isfinite(reconcile_seconds) or not MIN_RECONCILE <= reconcile_seconds <= MAX_RECONCILE:
        raise ValueError("Reconciliation interval outside permitted range")
    queue = DirtyRootQueue(roots, clock=clock)
    deadline = clock() + seconds
    batches = scans = entries = overflows = periodic = 0

    def report(status: str) -> WatchReport:
        return WatchReport(status, batches, scans, entries, overflows, periodic)

    def stopped() -> bool:
        return cancel is not None and cancel()

    def expired() -> bool:
        return clock() >= deadline

    def abort() -> bool:
        return stopped() or expired()

    if stopped():
        return report("stopped")
    try:
        with RootEventAdapter(store, roots) as adapter:
            grants = {grant.path: grant for grant in adapter.grants}
            queue.mark_overflow()  # initial reconciliation, not a lost event
            next_periodic = clock() + reconcile_seconds
            while not abort():
                hints = adapter.drain()
                if hints.overflow:
                    overflows += 1
                    queue.mark_overflow()
                for root in hints.roots:
                    if not queue.mark_dirty(root):
                        raise WatchInvalidated("Event outside admitted session")
                now = clock()
                if now >= next_periodic:
                    periodic += 1
                    queue.mark_overflow()
                    # Do not enqueue catch-up storms after a long scan/suspend.
                    next_periodic = now + reconcile_seconds
                batch = queue.take_ready()
                if batch is not None:
                    for root in batch.roots:
                        adapter.validate()
                        try:
                            result = scan_root(store, grants[root], cancel=abort,
                                               require_same_grant=True)
                        except ValueError:
                            # A grant can change between validate() and BEGIN.
                            return report("invalidated")
                        if result.errors or result.truncated:
                            return report("partial")
                        scans += 1
                        entries += result.indexed
                    queue.complete(batch)
                    batches += 1
                    adapter.validate()
                # Even a flood of readable events cannot cause a busy loop.
                if not abort():
                    sleep(min(POLL_SECONDS, max(0.0, deadline - clock())))
    except WatchInvalidated:
        return report("invalidated")
    except ScanCanceled:
        return report("stopped" if stopped() else "deadline-during-scan")
    return report("stopped" if stopped() else "elapsed")
