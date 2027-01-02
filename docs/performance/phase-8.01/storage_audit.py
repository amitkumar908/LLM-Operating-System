"""Time production storage paths on private disposable SQLite fixtures."""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from bench import stats, timed
from nanobot.api.application import create_app
from nanobot.session import memory_manager
from p5_review import scale
from phase2_support import client_for
from phase5 import context_comparison


async def large(root):
    docs = root / "large-docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "large-history")
    result = {}
    async with client_for(app) as client:
        store = app.state.history
        cid = store.create("Synthetic archive")
        with store.tx(True) as db:
            db.executemany(
                "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                [(f"r{i}", cid, i) for i in range(5000)],
            )
            db.executemany(
                "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,'fact',?,'explicit',1,?,?)",
                [
                    (f"m{i}", cid, f"Survey {i} group{i % 100}", i, i)
                    for i in range(10000)
                ],
            )

        def memory():
            return memory_manager.page(
                store, cid, "group77", None, None, None, "updated", 0, 20
            )

        sqls = []
        connect = store.connect

        def traced():
            db = connect()
            db.set_trace_callback(
                lambda sql: (
                    sqls.append(sql)
                    if sql.lstrip().upper().startswith("SELECT")
                    else None
                )
            )
            return db

        with patch.object(store, "connect", traced):
            assert memory()["total"] == 100
            response = await client.get("/task-history?limit=20")
            assert len(response.json()["items"]) == 20
        with store.tx() as db:
            db.create_function("folded", 1, str.casefold, deterministic=True)
            for name, sql in (
                ("memory_count", next(q for q in sqls if "count(*) FROM memory" in q)),
                (
                    "memory_page",
                    next(
                        q
                        for q in sqls
                        if "SELECT * FROM memory WHERE" in q and "folded" in q
                    ),
                ),
                ("tasks", next(q for q in sqls if "LEFT JOIN approval_record" in q)),
            ):
                result[name] = {
                    "plan": [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql)],
                    "execute_fetch_ms": stats(
                        [
                            timed(lambda sql=sql: list(db.execute(sql)))[0]
                            for _ in range(20)
                        ]
                    ),
                }
            result["schema_version"] = db.execute("PRAGMA user_version").fetchone()[0]
            result["index_count"] = db.execute(
                "SELECT count(*) FROM sqlite_master WHERE type='index'"
            ).fetchone()[0]
        result["memory_store_ms"] = stats([timed(memory)[0] for _ in range(20)])
        result["task_asgi_ms"] = stats([await task_ms(client) for _ in range(20)])
        payload = memory()
        result["json_encode_ms"] = stats(
            [timed(lambda: json.dumps(payload))[0] for _ in range(50)]
        )

        def write():
            with store.tx(True) as db:
                db.execute(
                    "UPDATE conversation SET revision=revision+1 WHERE id=?", (cid,)
                )

        with ThreadPoolExecutor(2) as pool:
            mixed = {k: [] for k in ["reader", "writer"]}
            for _ in range(20):
                futures = [pool.submit(timed, fn) for fn in (memory, write)]
                for key, f in zip(mixed, futures):
                    mixed[key].append(f.result()[0])
        result["mixed_ms"] = {k: stats(v) for k, v in mixed.items()}
        result["file_bytes_before_delete"] = store.path.stat().st_size
        result["delete_cascade_ms"] = timed(lambda: store.change(cid))[0]
        with store.tx() as db:
            assert db.execute("select count(*) from memory").fetchone()[0] == 0
            assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
            result["freelist_pages_after_delete"] = db.execute(
                "pragma freelist_count"
            ).fetchone()[0]
    return result


async def task_ms(client):
    start = time.perf_counter()
    r = await client.get("/task-history?limit=20")
    r.raise_for_status()
    return (time.perf_counter() - start) * 1000


def run(root):
    history = scale.histories(root)
    store = scale.store_at(root, "context")
    try:
        context = context_comparison(store)
    finally:
        store.close()
    return {
        "history": history,
        "large": asyncio.run(large(root)),
        "context": context,
        "documents": [scale.documents(root, n) for n in (10, 100, 500)],
        "health_during_index": asyncio.run(scale.responsiveness(root)),
        "conditions": "Warm OS cache; new store connection per production transaction. SQL-only samples reuse the same connection. 500 documents use four separate 125-document workspaces.",
    }
