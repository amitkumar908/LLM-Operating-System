"""Reproduce the frozen lexical evaluation, small SQLite workloads and crash check offline."""

import argparse
import hashlib
import json
import math
import os
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

# Direct execution under Python -I must import this checkout, including in the crash child.
# ruff: noqa: E402
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nanobot.agent.inference import Usage, fit
from nanobot.permissions.workspace import Workspace
from nanobot.session import retrieval
from nanobot.session.continuity import context
from nanobot.session.storage import History


def milliseconds(start):
    return round((time.perf_counter() - start) * 1000, 3)


def evaluate(store, queries, k=3):
    relevant = slots = matched = valid = returned = absent = correct_absent = successful = 0
    reciprocal = 0.0
    times = []
    results = []
    for query, labels in queries:
        start = time.perf_counter()
        hits = retrieval.search(store, query, k)
        times.append(milliseconds(start))
        names = [h["path"] for h in hits]
        ranks = [i for i, name in enumerate(names, 1) if name in labels]
        matched += len(ranks)
        relevant += len(labels)
        successful += bool(ranks)
        reciprocal += 1 / min(ranks) if ranks else 0
        slots += k
        absent += not labels
        correct_absent += not labels and not hits
        for hit in hits:
            valid += retrieval.lookup(store, hit["citation"])["excerpt"] == hit["excerpt"]
        returned += len(hits)
        results.append(names)
    return dict(
        queries=len(queries),
        precision_at_3=[matched, slots],
        recall_at_3=[matched, relevant],
        evidence_coverage=[successful, len(queries) - absent],
        mrr_answerable=[round(reciprocal, 3), len(queries) - absent],
        valid_citations=[valid, returned],
        correct_empty=[correct_absent, absent],
        median_query_ms=statistics.median(times),
        p95_query_ms=sorted(times)[math.ceil(0.95 * len(times)) - 1],
        returned_paths_in_fixture_order=results,
    )


def journal(root, mode):
    with closing(sqlite3.connect(root / (mode + ".db"))) as db:
        assert db.execute("PRAGMA journal_mode=" + mode).fetchone()[0] == mode.lower()
        db.execute("CREATE TABLE sample(body TEXT)")
        start = time.perf_counter()
        for i in range(32):
            with db:
                db.execute("INSERT INTO sample VALUES(?)", (str(i) * 128,))
            assert db.execute("SELECT count(*) FROM sample").fetchone()[0] == i + 1
        elapsed = milliseconds(start)
        sizes = [p.stat().st_size for p in root.glob(mode + ".db*")]
    return dict(transactions=32, elapsed_ms=elapsed, open_database_and_companions_bytes=sum(sizes))


def crash_child(root, cid):
    # The parent creates this isolated database for the sole purpose of this crash.
    store = History(Workspace(root / "docs"), root / "crash")
    rid = store.begin(cid, "Committed prompt")
    with store.tx(True) as db:
        store.append(db, rid, {"role": "assistant", "content": "Uncommitted reply"})
        os._exit(23)


def crash_test(root):
    store = History(Workspace(root / "docs"), root / "crash")
    cid = store.create("Crash fixture")
    store.close()
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-X",
            "utf8",
            str(Path(__file__).resolve()),
            "--crash",
            str(root),
            cid,
        ],
        timeout=45,
    )
    assert proc.returncode == 23
    try:
        rows = store.export(cid)
        assert [m["content"] for m in rows["messages"]] == ["Committed prompt"]
        assert rows["runs"][0]["status"] == "interrupted"
        with store.tx() as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        return {
            "committed_prompts": 1,
            "partial_replies": 0,
            "interrupted_runs": 1,
            "replayed_runs": 0,
            "integrity": "ok",
        }
    finally:
        store.close()


def context_comparison(store):
    cid = store.create("Context workload")
    transcript = []
    for i in range(32):
        prompt = f"Project turn {i}. " + "a" * 90
        answer = {"role": "assistant", "content": "Recorded."}
        transcript.extend([{"role": "user", "content": prompt}, answer])
        rid = store.begin(cid, prompt)
        store.finish(rid, "completed", [answer])
    store.remember(cid, "Deployment requires approval", "project")
    store.remember(cid, "Garden rotation on Friday", "fact")
    query = "Review deployment"
    system = {"role": "system", "content": "Local fixture rules."}
    result = {}
    for mode in ("phase4_fit", "phase5_select_and_fit"):
        times = []
        for _ in range(20):
            start = time.perf_counter()
            history = transcript
            if mode == "phase5_select_and_fit":
                _, history, _, _, _, metrics = context(store, cid, query)
            window, estimate = fit(
                [system, *history, {"role": "user", "content": query}],
                [],
                None,
                "fixture",
                2048 - 256,
                Usage(),
            )
            times.append(milliseconds(start))
        result[mode] = dict(
            median_ms=statistics.median(times), input_estimate=estimate, window_messages=len(window)
        )
    result["memory_selection"] = [metrics["selected_memory"], metrics["omitted_memory"]]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--crash", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.crash:
        crash_child(Path(args.crash[0]), args.crash[1])
    cases = Path(__file__).with_name("phase5_cases.json").read_bytes()
    dataset = json.loads(cases)
    report = {
        "fixture_sha256": hashlib.sha256(cases).hexdigest(),
        "sqlite": sqlite3.sqlite_version,
        "k": 3,
    }
    with tempfile.TemporaryDirectory(prefix="phase5-synthetic-") as folder:
        root = Path(folder)
        docs = root / "docs"
        docs.mkdir()
        for name, body in dataset["documents"].items():
            path = docs / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(body, encoding="utf-8")
        for mode in ("native", "fallback"):
            store = History(Workspace(docs), root / mode)
            try:
                store.initialize()
                tracemalloc.start()
                start = time.perf_counter()
                with patch.object(
                    retrieval,
                    "ensure_fts",
                    retrieval.ensure_fts if mode == "native" else lambda db: False,
                ):
                    result = retrieval.refresh(store, list(dataset["documents"]))
                build = milliseconds(start)
                with store.tx() as db:
                    count = db.execute("SELECT count(*) FROM chunk").fetchone()[0]
                    plan = [
                        r[3]
                        for r in db.execute(
                            "EXPLAIN QUERY PLAN SELECT id FROM run WHERE conversation=? ORDER BY seq LIMIT 16",
                            ("synthetic",),
                        )
                    ]
                report[mode] = dict(
                    **result,
                    chunks=count,
                    build_ms=build,
                    index_and_schema_bytes=store.path.stat().st_size,
                    query_plan=plan,
                    **{s: evaluate(store, dataset[s]) for s in ("development", "held")},
                )
                report[mode]["python_peak_traced_bytes"] = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                if mode == "native":
                    report["context"] = context_comparison(store)
            finally:
                store.close()
        report["journals"] = {mode: journal(root, mode) for mode in ("delete", "wal")}
        report["process_exit_recovery"] = crash_test(root)
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (k, ctypes.c_size_t)
                for k in (
                    "peak_working",
                    "working",
                    "peak_paged",
                    "paged",
                    "peak_nonpaged",
                    "nonpaged",
                    "pagefile",
                    "peak_pagefile",
                )
            ]

        counters = Counters()
        counters.size = ctypes.sizeof(counters)
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = wintypes.HANDLE
        read = ctypes.windll.psapi.GetProcessMemoryInfo
        read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if not read(current(), ctypes.byref(counters), counters.size):
            raise ctypes.WinError()
        report["evaluator_peak_working_set_bytes"] = counters.peak_working
    content = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(content, encoding="utf8")
    else:
        print(content)


if __name__ == "__main__":
    main()
