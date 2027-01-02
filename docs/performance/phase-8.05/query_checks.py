"""Verify shared visibility, exact totals and number of aggregate passes without logging data."""

import asyncio
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, save
from nanobot.api.application import create_app
from nanobot.session import memory_manager


async def run(root):
    docs = root / "files"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "history")
    async with app.router.lifespan_context(app):
        store = app.state.history
        own = store.create("Source")
        dest = store.create("Destination")
        other = store.create("Unlinked")
        linked = store.remember(own, "Straße जल", "fact")
        memory_manager.link(store, own, linked, dest, 1)
        store.remember(dest, "जल reservoir", "project")
        store.remember(other, "जल private", "project")
        old = original("nanobot.session.memory_manager", "page")
        trials = Counter()
        for term in ("strasse", "जल", "missing", ""):
            for source in (None, "owned", "linked"):
                for order in ("created", "updated"):
                    for offset, limit in (
                        (0, 1),
                        (1, 1),
                        (2, 1),
                        (3, 1),
                        (0, 20),
                        (1, 20),
                    ):
                        args = (
                            store,
                            dest,
                            term,
                            None,
                            None,
                            source,
                            order,
                            offset,
                            limit,
                        )
                        counters = Counter()
                        connect = store.connect

                        def observed(counters=counters, connect=connect):
                            db = connect()
                            db.set_trace_callback(
                                lambda sql: (
                                    counters.update(["count"])
                                    if sql.startswith(
                                        "SELECT count(*) FROM memory WHERE"
                                    )
                                    else None
                                )
                            )
                            return db

                        baseline = old(*args)
                        with patch.object(store, "connect", observed):
                            result = memory_manager.page(*args)
                        assert result == baseline
                        assert all(
                            r["conversation"] in (own, dest) for r in result["items"]
                        )
                        inferred = len(result["items"]) < limit and (
                            bool(result["items"]) or offset == 0
                        )
                        assert counters["count"] == int(not inferred)
                        trials["derived" if inferred else "counted"] += 1
        with store.tx() as db:
            indices = {}
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ):
                table = row[0]
                entries = db.execute(
                    "SELECT name,origin FROM pragma_index_list(?)", (table,)
                ).fetchall()
                if entries:
                    indices[table] = [
                        {
                            "name": r[0],
                            "origin": r[1],
                            "columns": [
                                t[0]
                                for t in db.execute(
                                    "SELECT name FROM pragma_index_info(?) ORDER BY seqno",
                                    (r[0],),
                                )
                            ],
                        }
                        for r in entries
                    ]
        return {
            "exact_ordered_pages": sum(trials.values()),
            "aggregate_pass_checks": dict(trials),
            "indexes_by_table": indices,
        }


if __name__ == "__main__":
    with private() as root:
        save(HERE / "query-checks.json", asyncio.run(run(root)))
