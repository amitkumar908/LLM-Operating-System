"""Bounded synthetic production-store workloads. Larger collections use separate authorized roots."""

import argparse
import asyncio
import ctypes
import json
import math
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from nanobot.permissions.workspace import Workspace  # noqa: E402
from nanobot.session import retrieval  # noqa: E402
from nanobot.session.continuity import context  # noqa: E402
from nanobot.session.storage import History  # noqa: E402


def measure(fn):
    start = time.perf_counter()
    value = fn()
    return (time.perf_counter() - start) * 1000, value


def stats(numbers):
    return {
        "n": len(numbers),
        "median_ms": round(statistics.median(numbers), 3),
        "p95_ms": round(sorted(numbers)[math.ceil(0.95 * len(numbers)) - 1], 3),
        "min_ms": round(min(numbers), 3),
        "max_ms": round(max(numbers), 3),
    }


class Counted(History):
    counter = None

    def connect(self):
        db = super().connect()
        if self.counter is not None:

            def count(statement):
                if statement.lstrip().upper().startswith("SELECT"):
                    self.counter += 1

            db.set_trace_callback(count)
        return db


def store_at(root, name):
    docs = root / name
    docs.mkdir()
    return Counted(Workspace(docs), root / "history")


def plans(store, cid):
    queries = {
        "page": "SELECT m.*,r.seq,r.status FROM run r JOIN message m ON m.run=r.id WHERE r.conversation=? AND r.seq BETWEEN 0 AND 9223372036854775807 AND m.id>0 AND m.id<=9223372036854775807 ORDER BY r.seq DESC,m.id DESC LIMIT 50",
        "recent": "SELECT id FROM run WHERE conversation=? AND status='completed' ORDER BY seq DESC LIMIT 16",
        "receipt": "SELECT path FROM source WHERE run=?",
        "memory": "SELECT * FROM memory WHERE conversation=? ORDER BY updated DESC",
        "listing": "SELECT id FROM conversation ORDER BY created,id LIMIT 50",
        "source_deletion": "SELECT run FROM source WHERE path_key=?",
    }
    with store.tx() as db:
        return {
            key: [
                r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql, (cid,) if "?" in sql else ())
            ]
            for key, sql in queries.items()
        }


def histories(root):
    results = {}
    store = store_at(root, "conversations")
    try:
        init = measure(store.initialize)[0]
        for size in (100, 1000, 10000):
            cid = store.create("Synthetic history")
            # Seed en masse so setup does not dominate the timing of real two-commit turns.
            with store.tx(True) as db:
                for i in range(size // 2):
                    rid = f"{cid}-{i}"
                    db.execute(
                        "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                        (rid, cid, i),
                    )
                    for role in ("user", "assistant"):
                        store.append(db, rid, {"role": role, "content": f"Fixture event {i}"})
            cold = measure(lambda: store.page(cid, latest=True))[0]
            inserts = []

            def turn():
                rid = store.begin(cid, "A synthetic prompt")
                store.finish(rid, "completed", [{"role": "assistant", "content": "Done"}])

            for _ in range(12):
                inserts.append(measure(turn)[0])
            timings = {}
            for name, func in (
                ("latest50", lambda: store.page(cid, latest=True)),
                ("context", lambda: context(store, cid, "Continue")),
            ):
                samples = [measure(func)[0] for _ in range(15)]
                store.counter = 0
                func()
                timings[name] = {**stats(samples), "selects": store.counter}
                store.counter = None
            results[size] = {
                "initial_messages": size,
                "initialization_ms": init,
                "first_page_ms": cold,
                "two_commit_insert": stats(inserts),
                **timings,
                "db_bytes": store.path.stat().st_size,
                "query_plans": plans(store, cid),
            }
    finally:
        store.close()
    return results


def documents(root, size):
    stores = []
    builds = []
    refresh = []
    first = []
    samples = []
    init = []
    batch = []
    try:
        for shard, offset in enumerate(range(0, size, 125)):
            store = store_at(root, f"docs-{size}-{shard}")
            stores.append(store)
            init.append(measure(store.initialize)[0])
            names = []
            for i in range(offset, min(offset + 125, size)):
                path = store.boundary.root / f"record-{i}.md"
                path.write_text(
                    f"Station register {i}\nService pad {i % 13} has a local gauge.\nMarker tag{i}.",
                    encoding="utf8",
                )
                names.append(path.name)
            start = time.perf_counter()
            for j in range(0, len(names), 32):
                batch.append(measure(lambda: retrieval.refresh(store, names[j : j + 32]))[0])
            builds.append((time.perf_counter() - start) * 1000)

            def query():
                return retrieval.search(store, f"tag{offset}", 3)

            ms, hits = measure(query)
            assert hits and hits[0]["path"] == names[0]
            first.append(ms)
            samples.extend(measure(query)[0] for _ in range(12))
            for j in range(5):
                (store.boundary.root / names[0]).write_text(
                    f"Revised tag{offset}. Revision {j}", encoding="utf8"
                )
                refresh.append(measure(lambda: retrieval.refresh(store, names[:1]))[0])
        return {
            "documents": size,
            "scopes": len(stores),
            "initialize": stats(init),
            "build_per_scope": stats(builds),
            "total_build_ms": round(sum(builds), 3),
            "index_batch": stats(batch),
            "index_one_changed": stats(refresh),
            "first_lookup_per_scope": stats(first),
            "warm_scoped_lookup": stats(samples),
            "bytes_all_scopes": sum(s.path.stat().st_size for s in stores),
        }
    finally:
        for store in stores:
            store.close()


async def responsiveness(root):
    import httpx

    from nanobot.api.application import create_app

    docs = root / "responsiveness"
    docs.mkdir()
    for i in range(32):
        (docs / f"n{i}.md").write_text(("A synthetic observation.\n" * 100), encoding="utf8")
    app = create_app(workspace=docs, history_directory=root / "private-http")
    origin = "http://127.0.0.1:8000"
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=origin, headers={"Origin": origin}
        ) as c,
    ):
        token = (await c.post("/session", json={"code": app.state.sessions.code})).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        samples = []

        async def busy():
            for _ in range(3):
                response = await c.post(
                    "/library/documents/index",
                    json={"paths": [f"n{i}.md" for i in range(32)], "rebuild": True},
                )
                response.raise_for_status()

        task = asyncio.create_task(busy())
        while not task.done():
            start = time.perf_counter()
            await asyncio.sleep(0.005)
            (await c.get("/health")).raise_for_status()
            samples.append((time.perf_counter() - start) * 1000)
        await task
        return stats(samples)


def peak_working_set():
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            ("peak", ctypes.c_size_t),
            ("rest", ctypes.c_size_t * 7),
        ]

    data = Counters()
    data.cb = ctypes.sizeof(data)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not read(current(), ctypes.byref(data), data.cb):
        raise ctypes.WinError()
    return data.peak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="p5-scale-") as work:
        root = Path(work)
        results = {
            "sqlite": sqlite3.sqlite_version,
            "history": histories(root),
            "documents": [documents(root, n) for n in (10, 100, 500, 1000)],
            "health_with_5ms_timer_during_index": asyncio.run(responsiveness(root)),
            "peak_process_working_set_bytes": peak_working_set(),
        }
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
