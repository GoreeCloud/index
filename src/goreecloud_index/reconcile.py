"""Bounded, in-memory dirty-root scheduling foundation.

A future trusted local watcher may mark a registered root dirty. Events are
hints, never consent or file paths to open. This module does not monitor,
read, index, authorize, or start a worker. Its caller owns the serialized
dispatch loop and must use the existing consent-checked scanner.
"""
from __future__ import annotations

import math
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .scanner import MAX_SELECTED_ROOTS


@dataclass(frozen=True)
class RefreshBatch:
    roots: tuple[str, ...]


class DirtyRootQueue:
    """One owner thread; fixed explicit root scope, at most one live batch.

    No event names, payloads, history or persistent state. Quiet-period
    coalescing is capped by a maximum delay; completion-based cooldown
    bounds retry frequency. Overflow dirties only the fixed session scope.
    Events arriving during dispatch stay pending for the next batch.
    """

    def __init__(self, roots: Sequence[str], *, quiet: float = 0.5,
                 max_delay: float = 2.0, cooldown: float = 1.0,
                 clock: Callable[[], float] = time.monotonic):
        if isinstance(roots, (str, bytes)) or not 1 <= len(roots) <= MAX_SELECTED_ROOTS:
            raise ValueError("Select a bounded set of monitored roots")
        scope = tuple(roots)
        if any(not isinstance(p, str) or not p.startswith("/") or p == "/"
               or "\x00" in p or len(p) > 4096 or os.path.normpath(p) != p
               or p.startswith("//") for p in scope):
            raise ValueError("Expected canonical absolute root identifiers")
        if len(set(scope)) != len(scope):
            raise ValueError("Duplicate monitored root")
        if not all(math.isfinite(x) for x in (quiet, max_delay, cooldown)):
            raise ValueError("Nonfinite scheduling interval")
        if not 0 < quiet <= max_delay <= 60 or not 0 < cooldown <= 60:
            raise ValueError("Scheduling intervals outside permitted bounds")
        self._scope = scope
        self._quiet = quiet
        self._max_delay = max_delay
        self._cooldown = cooldown
        self._clock = clock
        self._pending: set[str] = set()
        self._first: float | None = None
        self._last: float | None = None
        self._not_before = -math.inf
        self._active: RefreshBatch | None = None

    def _dirty(self, roots: Sequence[str]) -> None:
        if not roots:
            return
        now = self._clock()
        if not self._pending:
            self._first = now
        self._last = now
        self._pending.update(roots)

    def mark_dirty(self, root: str) -> bool:
        """Accept only an exact session root identifier; no path resolution."""
        if not isinstance(root, str) or root not in self._scope:
            return False
        self._dirty((root,))
        return True

    def mark_overflow(self) -> None:
        """Lost-event hint: reconcile the session, not every configured root."""
        self._dirty(self._scope)

    def take_ready(self) -> RefreshBatch | None:
        if self._active is not None or not self._pending:
            return None
        assert self._first is not None and self._last is not None
        due = max(self._not_before, min(self._last + self._quiet,
                                         self._first + self._max_delay))
        if self._clock() < due:
            return None
        batch = RefreshBatch(tuple(p for p in self._scope if p in self._pending))
        self._pending.clear()
        self._first = self._last = None
        self._active = batch
        return batch

    def complete(self, batch: RefreshBatch, *, retry: Sequence[str] = ()) -> None:
        """Finish exactly the active lease; retry only roots in that batch.

        The owner explicitly decides which failed roots remain eligible after
        rechecking consent; revoked roots must not be retried. If a scan was
        canceled, retry only if the session is still explicitly active.
        """
        if batch is not self._active:
            raise ValueError("Refresh batch is not the active lease")
        if isinstance(retry, (str, bytes)) or len(retry) > len(batch.roots):
            raise ValueError("Invalid retry selection")
        if any(not isinstance(p, str) or p not in batch.roots for p in retry):
            raise ValueError("Retry root was not in the active batch")
        if len(set(retry)) != len(retry):
            raise ValueError("Duplicate retry root")
        self._dirty(retry)
        self._active = None
        self._not_before = self._clock() + self._cooldown
