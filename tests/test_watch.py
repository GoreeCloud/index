"""Finite foreground session fixtures; no real user files or daemon."""
import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index import scanner, watch
from goreecloud_index.cli import main
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore


class Clock:
    def __init__(self):
        self.now = 0.0
        self.hook = lambda: None

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        self.hook()


@unittest.skipUnless(sys.platform == "linux", "Linux inotify required")
class WatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.a, self.b = self.base / "a", self.base / "b"
        self.a.mkdir()
        self.b.mkdir()
        self.env = patch.dict(os.environ, {"XDG_DATA_HOME": str(self.base / "data")})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.store = IndexStore()
        self.grant = self.store.add_root(self.a)
        self.store.add_root(self.b)
        self.clock = Clock()

    def run_session(self, **kwargs):
        return watch.watch_session(self.store, [str(self.a)], clock=self.clock,
                                   sleep=self.clock.sleep, **kwargs)

    def test_native_direct_event_and_periodic_nested_recovery(self):
        nested = self.a / "nested"
        nested.mkdir()
        (self.b / "unselected.txt").write_text("synthetic")
        direct = self.a / "direct.txt"
        child = nested / "missed.txt"
        def change():
            if self.clock.now == 2:
                direct.write_text("synthetic")
            if self.clock.now == 4:
                child.write_text("synthetic")
        self.clock.hook = change
        result = self.run_session(seconds=17, reconcile_seconds=15)
        self.assertEqual(result.status, "elapsed")
        self.assertEqual(result.completed_batches, 3)
        self.assertEqual(result.periodic_requests, 1)
        self.assertEqual([r.name for r in search_files(self.store, "direct")], ["direct.txt"])
        self.assertEqual([r.name for r in search_files(self.store, "missed")], ["missed.txt"])
        self.assertEqual(search_files(self.store, "unselected"), [])
        self.assertTrue((self.b / "unselected.txt").is_file())

    def test_revoked_session_stops_and_does_not_restart(self):
        def revoke():
            if self.clock.now == 1:
                self.store.remove_root(self.a)
                (self.a / "revoked.txt").write_text("synthetic")
        self.clock.hook = revoke
        result = self.run_session(seconds=4)
        self.assertEqual(result.status, "invalidated")
        self.assertEqual(result.completed_batches, 1)
        self.assertEqual(self.store.count(), 0)
        self.assertTrue((self.a / "revoked.txt").is_file())

    def test_strict_snapshot_checked_inside_scan_transaction(self):
        (self.a / "private.txt").write_text("sensitive-canary")
        original = scanner.scan_root
        def consent_race(store, root, **kwargs):
            store.set_root_content(self.a, True)
            return original(store, root, **kwargs)
        with patch.object(watch, "scan_root", side_effect=consent_race), \
                patch.object(scanner, "_read_text", wraps=scanner._read_text) as read:
            result = self.run_session(seconds=4)
            read.assert_not_called()
        self.assertEqual(result.status, "invalidated")
        self.assertEqual(self.store.count(), 0)

    def test_cancel_during_scan_rolls_back(self):
        (self.a / "first.txt").write_text("synthetic")
        flag = False
        original = scanner._read_text
        def read(*args, **kwargs):
            nonlocal flag
            flag = True
            return original(*args, **kwargs)
        with patch.object(scanner, "_read_text", side_effect=read):
            result = self.run_session(seconds=4, cancel=lambda: flag)
        self.assertEqual(result.status, "stopped")
        self.assertEqual(result.completed_root_scans, 0)
        self.assertEqual(self.store.count(), 0)

    def test_deadline_during_scan_reports_incomplete(self):
        (self.a / "first.txt").write_text("synthetic")
        original = scanner._read_text
        def read(*args, **kwargs):
            self.clock.now = 3
            return original(*args, **kwargs)
        with patch.object(scanner, "_read_text", side_effect=read):
            result = self.run_session(seconds=2)
        self.assertEqual(result.status, "deadline-during-scan")
        self.assertEqual(self.store.count(), 0)

    def test_partial_scan_stops_no_retry(self):
        with patch.object(watch, "scan_root", return_value=scanner.ScanReport(
                str(self.a), 1, 1, False, 0)) as scan:
            result = self.run_session(seconds=10)
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.completed_batches, 0)
        scan.assert_called_once()

    def test_bounds_and_unknown_root(self):
        for seconds, period in ((1, 60), (3601, 60), (float("nan"), 60), (60, 14)):
            with self.assertRaises(ValueError):
                self.run_session(seconds=seconds, reconcile_seconds=period)
        with self.assertRaises(ValueError):
            watch.watch_session(self.store, [str(self.base / "unknown")], seconds=2)
        self.assertEqual(self.store.count(), 0)

    def test_cli_json_and_signal_restoration(self):
        prior = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
        mock = watch.WatchReport("elapsed", 1, 1, 2, 0, 0)
        with patch.object(watch, "watch_session", return_value=mock) as session, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["watch", "--root", str(self.a), "--seconds", "2", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue()), mock.__dict__)
        self.assertEqual(session.call_args.kwargs["seconds"], 2)
        self.assertEqual({s: signal.getsignal(s) for s in prior}, prior)
        def stop(*args, **kwargs):
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
            self.assertTrue(kwargs["cancel"]())
            return watch.WatchReport("stopped", 0, 0, 0, 0, 0)
        with patch.object(watch, "watch_session", side_effect=stop), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["watch", "--root", str(self.a)]), 143)
        self.assertEqual({s: signal.getsignal(s) for s in prior}, prior)
