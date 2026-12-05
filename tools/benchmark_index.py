"""Bounded, disposable Index benchmark: no user roots, network or installation."""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from goreecloud_index.scanner import scan_root
from goreecloud_index.search import search_files
from goreecloud_index.storage import IndexStore

MIN_FILES, MAX_FILES = 100, 5000
MIN_RUNS, MAX_RUNS = 5, 50
STAMP = 1704067200000000000  # 2024-01-01T00:00:00Z


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def summarize(samples):
    ordered = sorted(samples)
    return {"median_ms": round(statistics.median(ordered), 3),
            "p95_ms": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 3)}


def benchmark(files=1000, runs=15):
    if not MIN_FILES <= files <= MAX_FILES or not MIN_RUNS <= runs <= MAX_RUNS:
        raise ValueError("Benchmark fixture or repetition count outside permitted range")
    with tempfile.TemporaryDirectory(prefix="gc-index-benchmark-") as tmp:
        base = Path(tmp)
        root = base / "fixture"
        root.mkdir()
        for i in range(10):
            (root / f"group-{i}").mkdir()
        for i in range(files):
            path = root / f"group-{i % 10}" / f"report-{i:05d}.txt"
            path.write_bytes(b"synthetic benchmark fixture\n")
            os.utime(path, ns=(STAMP, STAMP))
        store = IndexStore(base / "private" / "index.sqlite3")
        grant = store.add_root(root)
        timings = {}

        def scan(label, expected_removed=0):
            start = time.perf_counter_ns()
            result = scan_root(store, grant)
            timings[label] = round((time.perf_counter_ns() - start) / 1e6, 3)
            require(result.errors == 0 and not result.truncated, "Incomplete fixture scan")
            require(result.indexed == files + 10 - expected_removed, "Unexpected indexed count")
            require(result.removed_stale == expected_removed, "Unexpected stale removal count")

        scan("initial_scan_ms")
        scan("unchanged_full_rescan_ms")
        target = root / "group-0" / "report-00000.txt"
        require(len(search_files(store, "name:report-00000")) == 1, "Missing original target")
        target.write_bytes(b"synthetic edited fixture of different size\n")
        scan("one_edit_full_rescan_ms")
        hits = search_files(store, "name:report-00000")
        require(len(hits) == 1 and hits[0].size == target.stat().st_size, "Stale edited metadata")
        queries = {
            "filename": ("name:report-00000 ext:txt", 1),
            "fts": ("report ext:txt", 40),
            "combined": ("name:report ext:txt min-size:1 modified-from:2024-01-01", 40),
            "no_match": ("name:synthetic-nonexistent", 0),
        }
        search = {}
        for label, (query, count) in queries.items():
            expected = search_files(store, query)
            require(len(expected) == count and all(not h.snippet for h in expected),
                    "Unexpected fixture result or content exposure")
            samples = []
            for _ in range(runs):
                start = time.perf_counter_ns()
                hits = search_files(store, query)
                samples.append((time.perf_counter_ns() - start) / 1e6)
                require(hits == expected, "Nondeterministic fixture search results")
            search[label] = summarize(samples)

        # Verify stale entry reconciliation after a synthetic deletion.
        victim = root / "group-1" / "report-00001.txt"
        victim.unlink()
        scan("one_deletion_full_rescan_ms", expected_removed=1)
        require(not search_files(store, "name:report-00001"), "Deleted result persisted")

        # Revoke a subfolder after SQL selection but before final authorization.
        original = store.root_is_current
        calls = 0

        def exclude_after_query(root_record):
            nonlocal calls
            calls += 1
            if calls == 2:
                store.add_exclusion(root, target.parent)
            return original(root_record)

        with patch.object(store, "root_is_current", side_effect=exclude_after_query):
            start = time.perf_counter_ns()
            result = search_files(store, "name:report-00000")
            timings["inflight_exclusion_ms"] = round((time.perf_counter_ns() - start) / 1e6, 3)
        require(calls == 2 and not result, "In-flight exclusion did not suppress results")
        require(target.is_file() and not search_files(store, "name:report-00000"),
                "Exclusion altered source or retained result")
        store.remove_root(root)
        require(not search_files(store, "report") and target.is_file(), "Root revocation failed")
        return {"scope": "synthetic metadata-only full-scan baseline; not live indexing or GUI",
                "files": files, "runs_per_query": runs, "timings": timings,
                "search": search, "checks": {"edited_metadata": True, "deleted_metadata": True,
                "inflight_exclusion": True, "root_revocation": True, "source_preserved": True}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--files", type=int, default=1000, choices=range(MIN_FILES, MAX_FILES + 1),
                        metavar="100..5000")
    parser.add_argument("--runs", type=int, default=15, choices=range(MIN_RUNS, MAX_RUNS + 1),
                        metavar="5..50")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.files, args.runs), indent=2))


if __name__ == "__main__":
    main()
