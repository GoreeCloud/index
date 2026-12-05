"""Deterministic ties and the disposable benchmark contract."""
import os
import tempfile
import unittest
from pathlib import Path

from goreecloud_index.scanner import scan_root
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore
from tools.benchmark_index import benchmark, summarize


class SearchBaselineTests(unittest.TestCase):
    def test_equal_rank_uses_binary_path_tiebreak_before_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "fixture"
            root.mkdir()
            for group in ("zeta", "alpha", "beta"):
                folder = root / group
                folder.mkdir()
                file = folder / "common.txt"
                file.write_text("synthetic", encoding="utf-8")
                os.utime(file, ns=(1704067200000000000, 1704067200000000000))
            store = IndexStore(base / "db" / "index.sqlite3")
            grant = store.add_root(root)
            scan_root(store, grant)
            for query in ("name:common", "common ext:txt"):
                with self.subTest(query=query):
                    hits = search_files(store, query, limit=2)
                    self.assertEqual([Path(h.path).parent.name for h in hits], ["alpha", "beta"])
            scan_root(store, grant)
            self.assertEqual([Path(h.path).parent.name for h in search_files(store, "name:common", 2)],
                             ["alpha", "beta"])

    def test_benchmark_contract_and_bounds(self):
        for args in ((99, 5), (5001, 5), (100, 4), (100, 51)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                benchmark(*args)
        result = benchmark(100, 5)
        self.assertEqual(result["files"], 100)
        self.assertEqual(result["runs_per_query"], 5)
        self.assertTrue(all(result["checks"].values()))
        self.assertEqual(set(result["search"]), {"filename", "fts", "combined", "no_match"})
        self.assertEqual(summarize([1, 2, 3, 4, 5]), {"median_ms": 3, "p95_ms": 5})
