"""Metadata filters must be bounded, literal, conjunctive and consent-aware."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from goreecloud_index.apps import Application
from goreecloud_index.palette import collect_hits
from goreecloud_index.scanner import scan_root
from goreecloud_index.search import parse_query, search_files
from goreecloud_index.storage import IndexStore


class AdvancedFileFilterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base / "approved"
        self.root.mkdir()
        (self.root / "index folder").mkdir()
        (self.root / "index folder" / "Quarterly Report.txt").write_bytes(b"x" * 20)
        (self.root / "report_100%.txt").write_bytes(b"x" * 10)
        (self.root / "reportX100Y.txt").write_bytes(b"x" * 30)
        (self.root / "empty.txt").touch()
        self.store = IndexStore(base / "private" / "index.sqlite3")
        scan_root(self.store, self.store.add_root(self.root))

    def names(self, query):
        return {item.name for item in search_files(self.store, query)}

    def test_literal_quoted_filename_and_wildcards(self):
        self.assertEqual(self.names('name:"Quarterly Report"'), {"Quarterly Report.txt"})
        self.assertEqual(self.names("name:_100%"), {"report_100%.txt"})
        self.assertEqual(self.names("name:REPORT ext:txt min-size:10 max-size:20"),
                         {"Quarterly Report.txt", "report_100%.txt"})
        self.assertEqual(self.names("name:folder kind:folder"), {"index folder"})

    def test_size_bounds_inclusive_zero_and_no_directories(self):
        self.assertEqual(self.names("min-size:10 max-size:10"), {"report_100%.txt"})
        self.assertEqual(self.names("max-size:0"), {"empty.txt"})
        self.assertEqual(len(self.names("min-size:0")), 4)
        self.assertEqual(self.names("min-size:9223372036854775807"), set())

    def test_reject_invalid_and_conflicting_filters_even_without_roots(self):
        for query in ("name:", 'name:" "', "name:a name:b", "min-size:-1",
                      "min-size:+1", "min-size:1.5", "min-size:1KB",
                      "max-size:9223372036854775808", "max-size:١",
                      "min-size:20 max-size:10", "kind:folder min-size:0",
                      "max-size:0 MAX-SIZE:1", "name:" + "x" * 129,
                      "name:a\x00b"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                parse_query(query)

    def test_all_mode_filters_are_file_only(self):
        apps = [Application("synthetic.desktop", "name:index", "")]
        hits = collect_hits(self.store, "name:index", "all", applications=apps)
        self.assertEqual([(hit.kind, hit.title) for hit in hits], [("file", "index folder")])
        with self.assertRaises(ValueError):
            collect_hits(self.store, "name:index min-size:bad", "all", applications=apps)

    def test_inflight_exclusion_with_metadata_filter_fails_closed(self):
        original = self.store.root_is_current
        calls = 0

        def revoke(root):
            nonlocal calls
            calls += 1
            if calls == 2:
                self.store.add_exclusion(self.root, self.root / "index folder")
            return original(root)

        with patch.object(self.store, "root_is_current", side_effect=revoke):
            self.assertEqual(self.names("name:quarterly min-size:20"), set())
        self.assertEqual(calls, 2)
        self.assertTrue((self.root / "index folder" / "Quarterly Report.txt").exists())
