"""Measure paired ASGI operations and the projection cost of a bounded directory page."""

import argparse
import asyncio
import cProfile
import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixture import original, private, replay, save, stats, timed
from nanobot.api import workspace
from nanobot.api.application import create_app
from nanobot.api.runs import Submit
from phase2_support import FixtureProvider, client_for, configuration
from win_memory import memory


async def dataset(root, size, mode):
    folder = root / str(size)
    folder.mkdir()
    for i in range(size):
        (folder / f"file{i:04}.md").write_text("Survey marker", encoding="utf8")
    config = configuration(folder)
    app = create_app(
        configured=True,
        config_reader=lambda: config,
        provider_factory=lambda _: FixtureProvider(),
        history_directory=root / f"h{size}",
    )
    out = {}
    url = "/workspace/files?page_size=50"
    async with client_for(app) as c:
        store = app.state.history
        cid = store.create("Survey")
        with store.tx(True) as db:
            for i in range(size):
                rid = f"r{i}"
                db.execute(
                    "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                    (rid, cid, i),
                )
                store.append(db, rid, {"role": "user", "content": "Synthetic message"})
                db.execute(
                    "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,'fact',?,'explicit',1,?,?)",
                    (f"m{i}", cid, f"Survey {i % 10}", i, i),
                )
        (
            await c.post("/library/documents/index", json={"paths": ["file0000.md"]})
        ).raise_for_status()
        if mode == "pairs":
            old = original("nanobot.api.workspace", "browse")
            current = workspace.browse
            for series in range(2):
                rows = []
                for i in range(21):
                    pair = {}
                    for arm, fn in (
                        [("original", old), ("candidate", current)]
                        if (i + series) % 2
                        else [("candidate", current), ("original", old)]
                    ):
                        with patch.object(workspace, "browse", fn):
                            at = time.perf_counter()
                            reply = await c.get(url)
                            pair[arm] = (time.perf_counter() - at) * 1000
                            reply.raise_for_status()
                            payload = reply.json()
                            if len(pair) == 1:
                                expected = payload
                            else:
                                assert payload == expected
                    if i:
                        rows.append(pair)
                out[str(series + 1)] = {
                    "rows": rows,
                    **{
                        arm: stats([r[arm] for r in rows])
                        for arm in ("original", "candidate")
                    },
                }
            return out
        prof = cProfile.Profile()
        with prof:
            page = workspace.browse(
                app.state, "", 50, 0, "", False, "name", False, "all"
            )
        out["profile"] = {
            r.code.co_name: {
                "calls": r.callcount,
                "inclusive_ms": round(r.totaltime * 1000, 3),
            }
            for r in prof.getstats()
            if hasattr(r.code, "co_name")
            and r.code.co_name
            in (
                "browse",
                "browser_entry",
                "checked_stat",
                "browse_entries",
                "entry",
                "guess_type",
                "path_key",
            )
        }
        assert len(page["entries"]) == min(size, 50)
        base = "/library/conversations/" + cid
        calls = {
            "health": ("/health", None),
            "notifications": ("/health?workspace=true&notices_after=0", None),
            "conversations": ("/library/conversations", None),
            "messages": (base + "/messages?latest=true&limit=40", None),
            "create": ("/library/conversations", {"title": "Created fixture"}),
            "files": (url, None),
            "preview": ("/workspace/files/read?path=file0000.md&preview=true", None),
            "document_search": (
                "/library/documents/search",
                {"query": "Survey marker"},
            ),
            "memory_list": (base + "/memory-page?limit=20", None),
            "memory_search": (base + "/memory-page?term=Survey%201&limit=20", None),
            "tasks": ("/task-history?limit=20", None),
            "events": ("/runs/r0/events", None),
            "approvals": ("/task-history?approvals=true", None),
            "settings": ("/config", None),
        }

        def duration(at):
            return (time.perf_counter() - at) * 1000

        for name, (path, body) in calls.items():

            async def request(path=path, body=body):
                reply = await (c.get(path) if body is None else c.post(path, json=body))
                reply.raise_for_status()
                return reply

            first = await request()
            sizes = []
            samples = []
            cpu = time.process_time()
            at = time.perf_counter()
            for _ in range(30):
                start = time.perf_counter()
                reply = await request()
                samples.append(duration(start))
                sizes.append(len(reply.content))
            elapsed = time.perf_counter() - at
            spans = []
            tx = store.tx

            @contextmanager
            def measured(*args, tx=tx, spans=spans, **kwargs):
                start = time.perf_counter()
                try:
                    with tx(*args, **kwargs) as db:
                        yield db
                finally:
                    spans.append(duration(start))

            cpu_ms = (time.process_time() - cpu) * 1000
            with patch.object(store, "tx", measured):
                await request()
            out[name] = {
                "ms": stats(samples),
                "raw_ms": samples,
                "rps": 30 / elapsed,
                "cpu_ms": cpu_ms,
                "max_bytes": max(sizes),
                "errors": 0,
                "tx_scope_ms": sum(spans),
                "transactions": len(spans),
                "json_encode_ms": stats(
                    [
                        timed(lambda first=first: json.dumps(first.json()))[0]
                        for _ in range(10)
                    ]
                ),
            }

        async def burst():
            for _ in range(5):
                responses = await asyncio.gather(
                    *(
                        c.get(path)
                        for path in (
                            url,
                            "/health",
                            base + "/memory-page",
                            "/task-history",
                        )
                    )
                )
                assert all(r.is_success for r in responses)

        start = time.perf_counter()
        task = asyncio.create_task(burst())
        delay = []
        while not task.done():
            at = time.perf_counter()
            await asyncio.sleep(0.005)
            delay.append(max(0, duration(at) - 5))
        await task
        out["four_readers"] = {
            "rps": 20 / (time.perf_counter() - start),
            "lateness_ms": stats(delay),
        }
        token = c.headers["Authorization"]
        out["auth_valid_ms"] = stats(
            [timed(lambda: app.state.sessions.valid(token))[0] for _ in range(500)]
        )
        from uuid import uuid4

        body = {"prompt": "Fixture", "client_id": str(uuid4())}
        out["validate_ms"] = stats(
            [timed(lambda: Submit.model_validate(body))[0] for _ in range(100)]
        )
        out["process_bytes"] = memory()
        assert not store.active_transactions and not app.state.runs.jobs
    assert store.lease is None
    return out


async def run(mode, root):
    return {str(size): await dataset(root, size, mode) for size in (20, 200, 1000)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("baseline", "final", "pairs"))
    mode = parser.parse_args().mode
    with private() as root, replay("8.04", mode):
        save(HERE / (mode + "-api.json"), asyncio.run(run(mode, root)))
