"""Deterministic virtual-clock and synthetic scanner integration fixtures."""
import tempfile
import unittest
from pathlib import Path

from goreecloud_index.reconcile import DirtyRootQueue, RefreshBatch
from goreecloud_index.scanner import scan_selected
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class DirtyRootTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.queue = DirtyRootQueue(("/a", "/b"), clock=self.clock)

    def test_unknown_and_descendant_hints_never_expand_scope(self):
        for path in ("/c", "/a/sub", "/a/.", "", "/"):
            self.assertFalse(self.queue.mark_dirty(path))
        self.clock.now = 10
        self.assertIsNone(self.queue.take_ready())

    def test_duplicate_events_coalesce_with_maximum_delay(self):
        for t in (0.0, 0.4, 0.8, 1.2, 1.6, 1.9):
            self.clock.now = t
            self.assertTrue(self.queue.mark_dirty("/a"))
            self.assertIsNone(self.queue.take_ready())
        self.clock.now = 2.0
        batch = self.queue.take_ready()
        self.assertEqual(batch.roots, ("/a",))
        self.assertIsNone(self.queue.take_ready())
        self.queue.complete(batch)

    def test_overflow_and_events_during_active_batch(self):
        self.queue.mark_dirty("/b")
        self.clock.now = 0.5
        first = self.queue.take_ready()
        self.assertEqual(first.roots, ("/b",))
        self.queue.mark_overflow()
        self.queue.mark_dirty("/b")
        self.clock.now = 10
        self.assertIsNone(self.queue.take_ready())
        self.queue.complete(first)
        self.clock.now = 10.9
        self.assertIsNone(self.queue.take_ready())
        self.clock.now = 11
        second = self.queue.take_ready()
        self.assertEqual(second.roots, ("/a", "/b"))
        self.queue.complete(second)
        self.assertIsNone(self.queue.take_ready())

    def test_retry_scope_and_lease_identity(self):
        self.queue.mark_dirty("/a")
        self.clock.now = 0.5
        batch = self.queue.take_ready()
        for fake, retry in ((RefreshBatch(batch.roots), ()), (batch, ("/b",)),
                            (batch, ("/a", "/a")), (batch, "/a")):
            with self.assertRaises(ValueError):
                self.queue.complete(fake, retry=retry)
        self.queue.complete(batch, retry=("/a",))
        self.clock.now = 1.49
        self.assertIsNone(self.queue.take_ready())
        self.clock.now = 1.5
        again = self.queue.take_ready()
        self.assertEqual(again.roots, ("/a",))
        self.queue.complete(again)
        with self.assertRaises(ValueError):
            self.queue.complete(again)

    def test_configuration_bounds(self):
        for roots in ([], ["/"] , ["/a/../b"], ["//a"], ["/a"] * 2,
                      [f"/r{i}" for i in range(17)], "/a", ["relative"]):
            with self.subTest(roots=roots), self.assertRaises(ValueError):
                DirtyRootQueue(roots)
        for options in ({"quiet": 0}, {"max_delay": 0.1}, {"cooldown": 0},
                        {"cooldown": float("nan")}, {"max_delay": 61}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                DirtyRootQueue(["/a"], **options)

    def test_overflow_reconciliation_reuses_scanner_and_current_grants(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            a, b, other = (base / name for name in ("a", "b", "other"))
            store = IndexStore(base / "db" / "index.sqlite3")
            for root in (a, b, other):
                root.mkdir()
                store.add_root(root)
                (root / (root.name + "-sample.txt")).write_text("synthetic")
            queue = DirtyRootQueue([str(a), str(b)], clock=self.clock)
            queue.mark_overflow()
            self.clock.now = 0.5
            batch = queue.take_ready()
            self.assertEqual(batch.roots, (str(a), str(b)))
            store.remove_root(b)
            # The batch is a hint, not authority: existing scanner rejects the
            # stale selection before touching either root.
            with self.assertRaises(ValueError):
                scan_selected(store, batch.roots)
            self.assertEqual(store.count(), 0)
            queue.complete(batch, retry=(str(a),))
            self.clock.now = 1.5
            retry = queue.take_ready()
            self.assertEqual(retry.roots, (str(a),))
            reports = scan_selected(store, retry.roots)
            self.assertEqual([r.errors for r in reports], [0])
            queue.complete(retry)
            self.assertEqual(store.count(), 1)
            self.assertEqual([r.name for r in search_files(store, "sample")], ["a-sample.txt"])
            self.assertTrue((b / "b-sample.txt").is_file())
            self.assertTrue((other / "other-sample.txt").is_file())
