"""Repeat the writer and task controls on the same database with alternating arms."""

import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, save, stats, timed
from nanobot.api.application import create_app
from nanobot.session import memory_manager
from phase2_support import client_for
from storage_audit import task_ms


async def run(root):
    docs = root / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "h")
    with ThreadPoolExecutor(2) as pool:
        async with client_for(app) as client:
            store = app.state.history
            cid = store.create("Survey")
            with store.tx(True) as db:
                db.executemany(
                    "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,'fact',?,'explicit',1,?,?)",
                    (
                        (f"m{i}", cid, f"Survey {i} group{i % 100}", i, i)
                        for i in range(10000)
                    ),
                )
                db.executemany(
                    "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                    ((f"r{i}", cid, i) for i in range(5000)),
                )

            def read():
                return memory_manager.page(
                    store, cid, "group77", None, None, None, "updated", 0, 20
                )

            def write():
                with store.tx(True) as db:
                    db.execute(
                        "UPDATE conversation SET revision=revision+1 WHERE id=?", (cid,)
                    )

            functions = {
                "original": original("nanobot.session.memory_manager", "page"),
                "candidate": memory_manager.page,
            }
            result = {}
            for series in range(2):
                rows = {
                    key: {"reader": [], "writer": [], "task": []} for key in functions
                }
                for i in range(41):
                    for key in (
                        list(functions) if (i + series) % 2 else list(functions)[::-1]
                    ):
                        with patch.object(memory_manager, "page", functions[key]):
                            futures = [pool.submit(timed, f) for f in (read, write)]
                            read_ms, ans = futures[0].result()
                            assert ans["total"] == 100
                            write_ms = futures[1].result()[0]
                            latency = await task_ms(client)
                            if i:
                                for name, v in zip(
                                    ("reader", "writer", "task"),
                                    (read_ms, write_ms, latency),
                                ):
                                    rows[key][name].append(v)
                result[str(series + 1)] = {
                    a: {k: {"raw_ms": v, "ms": stats(v)} for k, v in r.items()}
                    for a, r in rows.items()
                }
            return result


if __name__ == "__main__":
    with private() as root:
        save(HERE / "paired-contention.json", asyncio.run(run(root)))
