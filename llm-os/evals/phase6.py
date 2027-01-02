"""Measured, loopback-only Phase 6 workflow sampler. No live inference or accounts."""

import asyncio
import json
import math
import os
import runpy
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

BACKEND = Path(__file__).resolve().parents[1]


def summary(values):
    values = sorted(values)
    return {
        "n": len(values),
        "p50": round(statistics.median(values), 3),
        "p95": round(values[math.ceil(0.95 * len(values)) - 1], 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


def working_set():
    if os.name != "nt":
        return int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("faults", wintypes.DWORD),
            ("peak", ctypes.c_size_t),
            ("working", ctypes.c_size_t),
            ("rest", ctypes.c_size_t * 6),
        ]

    data = Counters()
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    read = ctypes.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    data.cb = ctypes.sizeof(data)
    if not read(current(), ctypes.byref(data), data.cb):
        raise ctypes.WinError()
    return data.working


async def measure(root):
    from phase2_support import FixtureProvider, client_for

    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse

    docs = root / "synthetic"
    docs.mkdir()
    provider = FixtureProvider()

    async def fixture(**kwargs):
        await asyncio.sleep(0.015)
        return LLMResponse("Synthetic completion")

    provider.chat = fixture
    app = create_app(workspace=docs, history_directory=root / "history", local_provider=provider)
    buckets, states = defaultdict(list), defaultdict(int)

    start_cpu, start_wall = time.process_time(), time.perf_counter()
    samples = []
    start_tasks = set(asyncio.all_tasks())
    async with client_for(app) as c:
        cid = (await c.post("/library/conversations", json={"title": "Sampler"})).json()["id"]
        url = "/conversations/" + cid + "/runs"

        def sample():
            with app.state.history.tx() as db:
                queued = db.execute("SELECT count(*) FROM run WHERE status='queued'").fetchone()[0]
            samples.append(
                {
                    "queued": queued,
                    "jobs": len(app.state.runs.jobs),
                    "rss": working_set(),
                    "tasks": len(asyncio.all_tasks()),
                }
            )

        for batch in range(40):
            # 20 sequential admissions, then 20 bursts of five.
            count = 1 if batch < 20 else 5

            async def send(i):
                data = {"client_id": str(uuid4()), "prompt": "Synthetic measurement"}
                before = time.perf_counter()
                res = await c.post(url, json=data)
                res.raise_for_status()
                buckets["submission_ms"].append((time.perf_counter() - before) * 1000)
                rid = res.json()["id"]
                before = time.perf_counter()
                assert (await c.post(url, json=data)).json()["id"] == rid
                buckets["duplicate_ms"].append((time.perf_counter() - before) * 1000)
                return rid

            ids = await asyncio.gather(*(send(i) for i in range(count)))
            sample()
            cancel_times = {}
            if batch >= 20:
                for rid in (ids[0], ids[-1]):
                    start = time.perf_counter()
                    ack = await c.post("/runs/" + rid + "/cancel")
                    ack.raise_for_status()
                    if ack.json()["status"] in {"cancelling", "cancelled"}:
                        cancel_times[rid] = start
                        buckets["cancel_ack_ms"].append((time.perf_counter() - start) * 1000)
                        task = app.state.runs.jobs.get(rid)
                        if task:
                            await asyncio.gather(task, return_exceptions=True)
                        buckets["cancel_cleanup_ms"].append((time.perf_counter() - start) * 1000)

            async def observe(rid):
                cursor = 0
                while True:
                    result = await c.get("/runs/" + rid + "/events", params={"after": cursor})
                    result.raise_for_status()
                    observed = time.time()
                    for event in result.json():
                        buckets["event_observed_ms"].append(max(0, observed - event["at"]) * 1000)
                        cursor = event["seq"]
                        if event["kind"] in {"completed", "cancelled"}:
                            return
                    await asyncio.sleep(0.005)

            await asyncio.wait_for(asyncio.gather(*(observe(rid) for rid in ids)), 10)
            for rid in ids:
                row = (await c.get("/runs/" + rid)).json()
                states[row["status"]] += 1
                if row["started"]:
                    buckets["queue_ms"].append(max(0, row["started"] - row["created"]) * 1000)
                    buckets["execution_ms"].append(max(0, row["finished"] - row["started"]) * 1000)
            start = time.perf_counter()
            with app.state.history.tx(True) as db:
                # Measure an actual small durable write on the existing conversation.
                db.execute("UPDATE conversation SET revision=revision+1 WHERE id=?", (cid,))
            buckets["sqlite_write_ms"].append((time.perf_counter() - start) * 1000)
            await asyncio.sleep(0)
            assert (
                not app.state.runs.jobs
                and not app.state.inflight
                and not app.state.history.active_transactions
            )
            sample()
    elapsed = time.perf_counter() - start_wall
    cpu = time.process_time() - start_cpu
    assert (
        sum(states.values()) == 120
        and states["cancelled"]
        and len(asyncio.all_tasks() - start_tasks) == 0
    )
    return {
        "states": dict(states),
        "ms": {k: summary(v) for k, v in buckets.items()},
        "elapsed_s": round(elapsed, 3),
        "cpu_s": round(cpu, 3),
        "cpu_percent_one_core": round(cpu * 100 / elapsed, 2),
        "rss_mib_first_peak_last": [
            round(x / 2**20, 2)
            for x in (samples[0]["rss"], max(s["rss"] for s in samples), samples[-1]["rss"])
        ],
        "max_observed_queue": max(s["queued"] for s in samples),
        "max_owned_jobs": max(s["jobs"] for s in samples),
        "max_sampled_async_tasks": max(s["tasks"] for s in samples),
        "owned_jobs_after_each_batch": 0,
        "new_async_tasks_after_shutdown": 0,
        "batches": 40,
    }


if __name__ == "__main__":
    sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]
    with tempfile.TemporaryDirectory(prefix="p6-measure-") as temp:
        root = Path(temp)
        runpy.run_path(str(BACKEND / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", False
        )
        print(json.dumps(asyncio.run(measure(root)), indent=2))
