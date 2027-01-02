"""Verify complete identity order over a 5,000-run task archive and a deleted memory tail."""

import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save
from nanobot.api.application import create_app
from nanobot.session import memory_manager
from phase2_support import client_for


async def check(root):
    docs = root / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=root / "history")
    async with client_for(app) as client:
        store = app.state.history
        cid = store.create("Synthetic tasks")
        with store.tx(True) as db:
            db.executemany(
                "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                ((f"run-{i}", cid, i) for i in range(5000)),
            )
            expected = [
                r[0]
                for r in db.execute(
                    "SELECT id FROM run WHERE conversation=? ORDER BY seq", (cid,)
                )
            ]
        after = 0
        seen = []
        while True:
            response = await client.get(
                "/task-history",
                params={
                    "sort": "oldest",
                    "limit": 100,
                    "after": after,
                    "conversation": cid,
                },
            )
            response.raise_for_status()
            page = response.json()
            seen.extend(r["id"] for r in page["items"])
            if not page["more"]:
                break
            after = page["items"][-1]["seq"]
        assert seen == expected
        for i in range(21):
            store.remember(cid, f"Observation {i}", "fact")

        def tail():
            return memory_manager.page(
                store, cid, "", None, None, None, "created", 20, 20
            )

        last = tail()
        assert last["total"] == 21 and len(last["items"]) == 1
        store.forget(cid, last["items"][0]["id"], revision=1)
        assert tail()["total"] == 20 and tail()["items"] == []
    return {
        "verified_task_ids": len(seen),
        "page_size": 100,
        "after_last_memory_deleted": {"total": 20, "rows": 0},
    }


if __name__ == "__main__":
    with private() as root:
        save(HERE / "pagination.json", asyncio.run(check(root)))
