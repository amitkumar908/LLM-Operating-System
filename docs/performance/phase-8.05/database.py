"""Controlled read pairs, deep history, backup and exact-result checks."""

import asyncio
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, replay, save, stats, timed
from nanobot.api.application import create_app
from nanobot.session import memory_manager as manager
from phase2_support import client_for


async def run(root, mode):
    docs = root / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "history")
    out = {}
    async with client_for(app) as c:
        store = app.state.history
        for size in (64, 10000):
            cid = store.create("Archive " + str(size))
            with store.tx(True) as db:
                db.executemany(
                    "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,'fact',?,'explicit',1,?,?)",
                    (
                        (
                            f"{size}-{i}",
                            cid,
                            f"Field {i} group{i % 100} Straße जल",
                            i,
                            i // 2,
                        )
                        for i in range(size)
                    ),
                )
            funcs = {"current": manager.page}
            if mode == "pairs":
                funcs["original"] = original("nanobot.session.memory_manager", "page")
            rows = {}
            for name, term, offset in (
                ("missing", "missing", 0),
                ("selective", "Field 19 ", 0),
                ("full", "STRASSE", 0),
                ("last", "जल", size - 3),
                ("past", "जल", size + 1),
            ):
                arms = {a: {"store": [], "api": []} for a in funcs}
                for i in range(21):
                    expected = None
                    for arm in list(funcs) if i % 2 else list(funcs)[::-1]:
                        with patch.object(manager, "page", funcs[arm]):
                            ms, payload = timed(
                                lambda cid=cid, term=term, offset=offset: manager.page(
                                    store,
                                    cid,
                                    term,
                                    None,
                                    None,
                                    None,
                                    "updated",
                                    offset,
                                    20,
                                )
                            )
                            start = time.perf_counter()
                            reply = await c.get(
                                "/library/conversations/" + cid + "/memory-page",
                                params={"term": term, "offset": offset, "limit": 20},
                            )
                            elapsed = (time.perf_counter() - start) * 1000
                            reply.raise_for_status()
                            assert payload == reply.json()
                            assert payload["total"] == (
                                {"missing": 0, "selective": 1}.get(name, size)
                            )
                            assert len(payload["items"]) == min(
                                20, max(0, payload["total"] - offset)
                            )
                            if expected is not None:
                                assert payload == expected
                            expected = payload
                            if i:
                                arms[arm]["store"].append(ms)
                                arms[arm]["api"].append(elapsed)
                rows[name] = {
                    arm: {k: {"ms": stats(v), "raw_ms": v} for k, v in data.items()}
                    for arm, data in arms.items()
                }
            out[str(size)] = rows
        cid = store.create("Watershed archive")
        with store.tx(True) as db:
            for i in range(500):
                rid = f"archive-{i}"
                db.execute(
                    "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                    (rid, cid, i),
                )
                for j in range(100):
                    store.append(
                        db, rid, {"role": "user", "content": f"Field record {i}-{j}"}
                    )
        latest = store.page(cid, latest=True)
        cursor = latest[0]["id"]

        def earlier():
            return store.page(cid, latest=True, before=cursor)

        assert len(earlier()) == 50 and earlier()[-1]["id"] < cursor
        out["50k"] = {
            k: stats([timed(fn)[0] for _ in range(20)])
            for k, fn in (
                ("latest", lambda: store.page(cid, latest=True)),
                ("older", earlier),
            )
        }
        for key, path, body in (
            (
                "conversation_search",
                "/library/palette-search",
                {"scope": "Conversations", "term": "archive"},
            ),
            ("task_sorted", "/task-history?status=completed&sort=oldest", None),
            ("approval_history", "/task-history?approvals=true", None),
            ("events", "/runs/archive-0/events", None),
        ):
            samples = []
            for _ in range(20):
                at = time.perf_counter()
                r = await (c.get(path) if body is None else c.post(path, json=body))
                r.raise_for_status()
                samples.append((time.perf_counter() - at) * 1000)
            out[key] = stats(samples)
        mid = store.remember(cid, "Field observation", "fact")
        out["correction_ms"] = timed(
            lambda: store.remember(
                cid, "Updated observation", "fact", mid=mid, revision=1
            )
        )[0]

        def contents(db):
            import hashlib

            return hashlib.sha256("\n".join(db.iterdump()).encode()).hexdigest()

        with (
            store.tx() as src,
            closing(sqlite3.connect(root / "restore.sqlite")) as dst,
        ):
            src.backup(dst)
            assert contents(src) == contents(dst)
            assert (
                dst.execute("pragma integrity_check").fetchone()[0] == "ok"
                and not dst.execute("pragma foreign_key_check").fetchall()
            )
        out["backup_restore"] = {
            "identical_sql_dump": True,
            "integrity": "ok",
            "foreign_key_errors": 0,
        }
        out["database_bytes"] = store.path.stat().st_size
    return out


if __name__ == "__main__":
    mode = sys.argv[1]
    with private() as root, replay("8.05", mode):
        save(HERE / (mode + "-study.json"), asyncio.run(run(root, mode)))
