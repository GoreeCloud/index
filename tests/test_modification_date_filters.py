"""Calendar filters use indexed mtime, strict UTC boundaries and existing consent."""
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from goreecloud_index.apps import Application
from goreecloud_index.palette import collect_hits
from goreecloud_index.scanner import scan_root
from goreecloud_index.search import parse_query, search_files
from goreecloud_index.storage import IndexStore


class ModificationDateFilterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base / "approved"
        self.root.mkdir()
        start = (date(2024, 2, 29) - date(1970, 1, 1)).days * 86_400_000_000_000
        for name, stamp in (
            ("report-early.txt", start - 1),
            ("report-start.txt", start),
            ("report-last.txt", start + 86_400_000_000_000 - 1),
            ("report-next.txt", start + 86_400_000_000_000),
        ):
            path = self.root / name
            path.write_bytes(b"test")
            os.utime(path, ns=(stamp, stamp))
        self.store = IndexStore(base / "private" / "index.sqlite3")
        scan_root(self.store, self.store.add_root(self.root))

    def names(self, query):
        return {item.name for item in search_files(self.store, query)}

    def test_inclusive_start_exclusive_end_and_conjunction(self):
        self.assertEqual(
            self.names("name:report ext:txt min-size:4 modified-from:2024-02-29 modified-before:2024-03-01"),
            {"report-start.txt", "report-last.txt"},
        )
        self.assertEqual(self.names("modified-before:2024-02-29"), {"report-early.txt"})
        self.assertEqual(self.names("modified-from:2024-03-01"), {"report-next.txt"})

    def test_reject_invalid_or_empty_ranges(self):
        for query in (
            "modified-from:", "modified-from:2023-02-29", "modified-before:2024-13-01",
            "modified-from:20240229", "modified-from:2024-2-29",
            "modified-before:2024-02-29T00:00:00Z", "modified-from:9999-01-01",
            "modified-from:1600-01-01", "modified-from:2024-02-29 MODIFIED-FROM:2024-03-01",
            "modified-from:2024-03-01 modified-before:2024-02-29",
            "modified-from:2024-02-29 modified-before:2024-02-29",
        ):
            with self.subTest(query=query), self.assertRaises(ValueError):
                parse_query(query)

    def test_all_mode_restricts_to_files(self):
        apps = [Application("synthetic.desktop", "modified-from:2024-03-01", "")]
        hits = collect_hits(self.store, "modified-from:2024-03-01", "all", applications=apps)
        self.assertEqual([(h.kind, h.title) for h in hits], [("file", "report-next.txt")])

    def test_indexed_timestamp_is_not_live_timestamp(self):
        os.utime(self.root / "report-start.txt", ns=(0, 0))
        self.assertIn("report-start.txt", self.names("modified-from:2024-02-29"))

    def test_inflight_revocation_suppresses_date_filtered_results(self):
        original = self.store.root_is_current
        calls = 0

        def revoke(root):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.store.remove_root(self.root)
            return original(root)

        with patch.object(self.store, "root_is_current", side_effect=revoke):
            self.assertEqual(self.names("modified-from:2024-02-29"), set())
        self.assertEqual(calls, 2)
        self.assertTrue((self.root / "report-start.txt").exists())
