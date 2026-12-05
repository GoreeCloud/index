"""Selected-root refresh must never broaden an explicit request."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index import scanner
from goreecloud_index.cli import main
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore


class SelectedScanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.a, self.b = self.base / "a", self.base / "b"
        self.a.mkdir()
        self.b.mkdir()
        self.env = patch.dict(os.environ, {"XDG_DATA_HOME": str(self.base / "data")})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.store = IndexStore()
        self.store.add_root(self.a, include_content=True)
        self.store.add_root(self.b, include_content=True)

    def test_explicit_refresh_never_reads_other_root(self):
        (self.a / "selected.txt").write_text("allowed-canary")
        (self.b / "other.txt").write_text("other-canary")
        with patch.object(scanner, "_read_text", wraps=scanner._read_text) as read:
            reports = scanner.scan_selected(self.store, [self.a])
        self.assertEqual([r.root for r in reports], [str(self.a)])
        self.assertEqual(read.call_count, 1)
        self.assertEqual([h.name for h in search_files(self.store, "allowed")], ["selected.txt"])
        self.assertEqual(search_files(self.store, "other"), [])
        self.assertTrue((self.b / "other.txt").is_file())

    def test_complete_selection_validation_before_scanning(self):
        alias = self.base / "alias"
        alias.symlink_to(self.a, target_is_directory=True)
        sub = self.a / "sub"
        sub.mkdir()
        for invalid in ([], [self.a, self.a / "."], [self.a, self.base / "unknown"],
                        [self.a, alias], [sub], [""], ["\x00"], [self.a] * 17,
                        str(self.a)):
            with self.subTest(invalid=invalid), patch.object(scanner, "scan_root") as scan:
                with self.assertRaises(ValueError):
                    scanner.scan_selected(self.store, invalid)
                scan.assert_not_called()
        self.assertEqual(self.store.count(), 0)
        self.assertEqual(len(self.store.roots()), 2)

    def test_revocation_between_selection_and_scan(self):
        (self.a / "first.txt").write_text("first-canary")
        (self.b / "second.txt").write_text("second-canary")
        real = scanner.scan_root
        def revoke_before_second(store, root, **kwargs):
            if root.path == str(self.a):
                store.remove_root(self.b)
            return real(store, root, **kwargs)
        with patch.object(scanner, "scan_root", side_effect=revoke_before_second):
            reports = scanner.scan_selected(self.store, [self.a, self.b])
        self.assertEqual([r.errors for r in reports], [0, 1])
        self.assertEqual(search_files(self.store, "second"), [])
        self.assertTrue((self.b / "second.txt").is_file())

    def test_replaced_root_is_partial_and_order_is_explicit(self):
        self.a.rename(self.base / "old")
        self.a.mkdir()
        (self.a / "unapproved.txt").write_text("unapproved-canary")
        (self.b / "approved.txt").write_text("approved-canary")
        reports = scanner.scan_selected(self.store, [self.b, self.a])
        self.assertEqual([r.root for r in reports], [str(self.b), str(self.a)])
        self.assertEqual([r.errors for r in reports], [0, 1])
        self.assertEqual(search_files(self.store, "unapproved"), [])
        self.assertEqual([h.name for h in search_files(self.store, "approved")], ["approved.txt"])

    def test_cancel_before_first_scan(self):
        with patch.object(scanner, "scan_root") as scan:
            with self.assertRaises(scanner.ScanCanceled):
                scanner.scan_selected(self.store, [self.a], cancel=lambda: True)
            scan.assert_not_called()

    def test_cli_json_and_unknown_selector_failure(self):
        (self.a / "first.txt").write_text("first")
        (self.b / "second.txt").write_text("second")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["scan", "--root", str(self.b), "--json"]), 0)
        doc = json.loads(out.getvalue())
        self.assertEqual(doc["status"], "ok")
        self.assertEqual([r["root"] for r in doc["roots"]], [str(self.b)])
        self.assertEqual(self.store.count(), 1)
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["scan", "--root", str(self.a), "--root", str(self.base), "--json"]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(self.store.count(), 1)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["scan", "--root", str(self.b), "--root", str(self.a), "--json"]), 0)
        self.assertEqual([r["root"] for r in json.loads(out.getvalue())["roots"]], [str(self.b), str(self.a)])
        self.assertEqual(self.store.count(), 2)
