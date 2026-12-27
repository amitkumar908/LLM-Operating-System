"""Measure paired Memory Manager endpoints and saved context in separate synthetic stores."""

import asyncio
import json
import runpy
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACK = HERE.parents[2] / "llm-os"


async def sample(root, size):
    from nanobot.session.continuity import context
    from phase2_support import client_for
    from test_phase5_application import setup

    _, app = setup(root)
    samples = {}
    async with client_for(app) as c:
        store = app.state.history
        with store.tx(True) as db:
            for i in range(size):
                if i % 100 == 0:
                    cid = store.new(db, f"Group {i // 100}")
                db.execute(
                    "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,?,?,?,1,?,?)",
                    (
                        f"record-{i}",
                        cid,
                        "fact" if i % 2 else "project",
                        f"Synthetic project preference {i}",
                        "owner",
                        i,
                        i,
                    ),
                )
        url = "/library/conversations/" + cid

        async def timed(name, method, endpoint, **opts):
            start = time.perf_counter()
            res = await c.request(method, endpoint, **opts)
            assert res.is_success, (res.status_code, res.text)
            samples.setdefault(name, []).append((time.perf_counter() - start) * 1000)
            return res.json() if res.content else None

        for i in range(5):
            page = await timed("list", "GET", url + "/memory-page")
            assert len(page["items"]) == min(size, 20)
            await timed(
                "page",
                "GET",
                url + "/memory-page",
                params={
                    "offset": 5 if size == 10 else 20,
                    "limit": 5 if size == 10 else 20,
                },
            )
            hits = await timed(
                "search", "GET", url + "/memory-page", params={"term": str(size - 1)}
            )
            assert hits["total"] >= 1
            await timed(
                "filter", "GET", url + "/memory-page", params={"category": "project"}
            )
            fact = {"body": f"Measured preference {i}", "category": "fact"}
            item = await timed("create", "POST", url + "/memory", json=fact)
            path = url + "/memory/" + item["id"]
            await timed(
                "update",
                "PATCH",
                path,
                json={**fact, "body": "Revised measurable preference", "revision": 1},
            )
            start = time.perf_counter()
            result = context(store, cid, "What is the project preference?")
            assert result[-1]["selected_memory"] <= 4
            samples.setdefault("context", []).append(
                1000 * (time.perf_counter() - start)
            )
            await timed("forget", "DELETE", path, params={"revision": 2})
        db_bytes = sum(
            p.stat().st_size for p in store.path.parent.glob(store.path.name + "*")
        )
    return {
        "records": size,
        "conversations": (size + 99) // 100,
        "database_bytes": db_bytes,
        "median_ms": {k: round(statistics.median(v), 2) for k, v in samples.items()},
    }


if __name__ == "__main__":
    sys.path[:0] = [str(BACK), str(BACK / "tests")]
    with tempfile.TemporaryDirectory(prefix="p707-measure-") as tmp:
        root = Path(tmp)
        runpy.run_path(str(BACK / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", False
        )
        result = []
        for size in (10, 100, 1000, 10000):
            folder = root / str(size)
            folder.mkdir()
            result.append(asyncio.run(sample(folder, size)))
    (HERE / "performance.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
    print(result)
