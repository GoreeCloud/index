"""Manual rescans avoid persistent writes only for fully identical rows."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index import scanner
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore


class RescanWriteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base / "fixture"
        self.root.mkdir()
        self.first = self.root / "first.txt"
        self.second = self.root / "second.txt"
        self.first.write_text("alpha-consented", encoding="utf-8")
        self.second.write_text("beta-consented", encoding="utf-8")
        self.store = IndexStore(base / "private" / "index.sqlite3")
        self.grant = self.store.add_root(self.root, include_content=True)
        scanner.scan_root(self.store, self.grant)

    def rows(self):
        with self.store.connect() as conn:
            return {r["path"]: tuple(r) for r in conn.execute("SELECT * FROM items")}

    def test_no_persistent_change_and_content_still_read(self):
        before = self.rows()
        conn = self.store.connect()
        try:
            version = conn.execute("PRAGMA data_version").fetchone()[0]
            with patch.object(scanner, "_read_text", wraps=scanner._read_text) as read:
                report = scanner.scan_root(self.store, self.grant)
                self.assertEqual(read.call_count, 2)
            self.assertEqual(report.indexed, 2)
            self.assertEqual(report.removed_stale, 0)
            self.assertEqual(report.errors, 0)
            self.assertEqual(self.rows(), before)
            self.assertEqual(conn.execute("PRAGMA data_version").fetchone()[0], version)
        finally:
            conn.close()

    def test_only_changed_rows_written_and_stale_deleted(self):
        before = self.rows()
        self.first.write_text("gamma-consented", encoding="utf-8")
        report = scanner.scan_root(self.store, self.grant)
        after = self.rows()
        self.assertEqual(report.indexed, 2)
        self.assertNotEqual(after[str(self.first)], before[str(self.first)])
        self.assertEqual(after[str(self.second)], before[str(self.second)])
        self.assertFalse(search_files(self.store, "alpha"))
        self.assertEqual([r.name for r in search_files(self.store, "gamma")], ["first.txt"])
        self.first.unlink()
        report = scanner.scan_root(self.store, self.grant)
        self.assertEqual(report.removed_stale, 1)
        self.assertFalse(search_files(self.store, "gamma"))
        self.assertEqual(self.rows()[str(self.second)], before[str(self.second)])

    def test_partial_scan_does_not_delete_unseen_rows(self):
        before = self.rows()
        report = scanner.scan_root(self.store, self.grant, limit=1)
        self.assertTrue(report.truncated)
        self.assertEqual(report.removed_stale, 0)
        self.assertEqual(self.rows(), before)

    def test_metadata_mode_downgrade_and_reenable(self):
        self.store.set_root_content(self.root, False)
        self.assertFalse(search_files(self.store, "alpha"))
        scanner.scan_root(self.store, self.grant)  # stale Root object cannot restore consent
        self.assertFalse(search_files(self.store, "alpha"))
        self.assertTrue(all(not row[7] for row in self.rows().values()))
        self.store.set_root_content(self.root, True)
        scanner.scan_root(self.store, self.grant)
        self.assertEqual([r.name for r in search_files(self.store, "alpha")], ["first.txt"])

    def test_legacy_null_identity_repaired_not_treated_as_identical(self):
        with self.store.connect() as conn:
            conn.execute("UPDATE items SET ctime_ns = NULL WHERE path = ?", (str(self.first),))
        self.assertFalse(search_files(self.store, "alpha"))
        scanner.scan_root(self.store, self.grant)
        self.assertEqual([r.name for r in search_files(self.store, "alpha")], ["first.txt"])

    def test_canceled_rescan_keeps_unseen_rows(self):
        before = self.rows()
        self.first.unlink()
        calls = 0
        def cancel():
            nonlocal calls
            calls += 1
            return calls >= 5
        with self.assertRaises(scanner.ScanCanceled):
            scanner.scan_root(self.store, self.grant, cancel=cancel)
        self.assertEqual(self.rows(), before)
        self.assertTrue(self.second.is_file())
