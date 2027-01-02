"""Time real scoped SQLite indexing, changed-file work, duplicate selection and lookup."""

import asyncio
import cProfile
import sqlite3
import sys
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, save, stats, timed

# isort: split
from backend_audit import loop_probe
from nanobot.session import retrieval
from p5_review import scale


def dense(revision):
    return "\n".join(
        f"Gauge {i:03} {revision if i == 0 else 0} marker. "
        + ("station measurement " * 42)
        for i in range(192)
    )


def run(root, arm):
    result = {}
    for size in (10, 100, 500, 1000):
        result[str(size)] = scale.documents(root, size)
    store = scale.store_at(root, "mixed")
    try:
        store.initialize()
        docs = store.boundary.root
        names = []
        for i in range(16):
            name = f"survey{i}.md"
            names.append(name)
            (docs / name).write_text(
                dense(0) if i == 0 else f"Gauge mark{i}", encoding="utf8"
            )
        times = Counter()
        sql = Counter()
        connect = sqlite3.connect

        class Measured(sqlite3.Connection):
            def execute(self, statement, *args):
                at = time.perf_counter()
                try:
                    return super().execute(statement, *args)
                finally:
                    sql[statement.split()[0].upper()] += (
                        time.perf_counter() - at
                    ) * 1000

            def executemany(self, statement, args):
                at = time.perf_counter()
                try:
                    return super().executemany(statement, args)
                finally:
                    sql["insert_chunks_including_fts_triggers"] += (
                        time.perf_counter() - at
                    ) * 1000

        def traced(*args, **kwargs):
            return connect(*args, **kwargs, factory=Measured)

        tx = store.tx

        @contextmanager
        def measured_tx(*args, **kwargs):
            with tx(*args, **kwargs) as db:
                yield db
                at = time.perf_counter()
            times["commit_close"] += (time.perf_counter() - at) * 1000

        with (
            patch.object(sqlite3, "connect", traced),
            patch.object(store, "tx", measured_tx),
            cProfile.Profile() as prof,
        ):
            built = retrieval.refresh(store, names, lines=40)
        assert built["changed"] == 16
        result["profile"] = {
            "sql_inclusive_ms": dict(sql),
            "tx_tail_ms": dict(times),
            "functions": {
                row.code.co_name: {
                    "calls": row.callcount,
                    "inclusive_ms": round(row.totaltime * 1000, 3),
                }
                for row in prof.getstats()
                if hasattr(row.code, "co_name")
                and row.code.co_name
                in ("refresh", "chunks", "read", "checked_stat", "path")
            },
        }
        controls = {}
        for label, fn in (
            (
                "unchanged_duplicated_selection",
                lambda: retrieval.refresh(store, names * 2, lines=40),
            ),
            (
                "explicit_rebuild",
                lambda: retrieval.refresh(store, names, lines=40, rebuild=True),
            ),
        ):
            samples = []
            for _ in range(8):
                ms, data = timed(fn)
                assert data["changed"] == (16 if label == "explicit_rebuild" else 0)
                samples.append(ms)
            controls[label] = stats(samples)
        result["controls_ms"] = controls
        current = retrieval.chunks
        old = original("nanobot.session.retrieval", "chunks")
        funcs = (
            {"current": current, "original": old}
            if arm == "final"
            else {"current": current}
        )
        for lines in (8, 40):
            data = {k: {"chunk_ms": [], "changed_file_ms": []} for k in funcs}
            for i in range(21):
                for j, key in enumerate(list(funcs) if i % 2 else list(funcs)[::-1]):
                    text = dense(10 + (2 * i + j) % 80)
                    (docs / names[0]).write_text(text, encoding="utf8")
                    with patch.object(retrieval, "chunks", funcs[key]):
                        ms, pieces = timed(
                            lambda text=text, lines=lines: list(
                                retrieval.chunks(text, lines, 1)
                            )
                        )
                        wall, output = timed(
                            lambda lines=lines: retrieval.refresh(
                                store, [names[0]], lines=lines
                            )
                        )
                    assert (
                        pieces == list(old(text, lines, 1)) and output["changed"] == 1
                    )
                    if i:
                        data[key]["chunk_ms"].append(ms)
                        data[key]["changed_file_ms"].append(wall)
            result["lines_" + str(lines)] = {
                k: {m: {"samples": v, "summary": stats(v)} for m, v in d.items()}
                for k, d in data.items()
            }
        hit = retrieval.search(store, "mark1", 1)[0]
        ref = hit["citation"]
        assert retrieval.lookup(store, ref)["excerpt"] == hit["excerpt"]
        (docs / "survey1.md").write_text("Replacement", encoding="utf8")
        with pytest.raises(KeyError):
            retrieval.lookup(store, ref)
        retrieval.refresh(store, ["survey1.md"])
        retrieval.remove(store, "survey1.md")
        assert not retrieval.search(store, "mark1", 1)
        result["stale_and_deleted"] = True
    finally:
        store.close()
    folder = root / "loop"
    folder.mkdir()
    result["event_loop"] = asyncio.run(loop_probe(folder))
    return result


if __name__ == "__main__":
    arm = sys.argv[1]
    with private() as root:
        fn = (
            original("nanobot.session.retrieval", "chunks")
            if arm == "baseline"
            else retrieval.chunks
        )
        with patch.object(retrieval, "chunks", fn):
            save(HERE / (arm + ".json"), run(root, arm))
