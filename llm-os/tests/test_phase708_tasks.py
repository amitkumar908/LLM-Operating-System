"""Conversation-scoped task pagination and public transcript contracts."""

from uuid import uuid4

from phase2_support import client_for
from test_phase5_application import setup


async def test_task_cursors_survive_new_admissions_and_scope_changes(tmp_path):
    _, app = setup(tmp_path)
    async with client_for(app) as client:
        store = app.state.history
        first, second = store.create("First"), store.create("Second")
        tasks = []
        for _ in range(6):
            for cid in (first, second):
                key = str(uuid4())
                rid = store.begin(cid, "Local prompt", key)
                store.finish(rid, "completed", [{"role": "assistant", "content": "Local result"}])
                if cid == first:
                    tasks.append((rid, key))
        url = f"/conversations/{first}/runs"
        head = (await client.get(url, params={"latest": True, "limit": 3})).json()
        assert [row["id"] for row in head] == [rid for rid, _ in tasks[-3:][::-1]]
        assert all(row["created"] > 0 for row in head)
        store.finish(store.begin(first, "Concurrent admission"), "completed")
        tail = (
            await client.get(url, params={"latest": True, "limit": 3, "before": head[-1]["seq"]})
        ).json()
        assert [row["id"] for row in tail] == [rid for rid, _ in tasks[:3][::-1]]
        rid, key = tasks[0]
        assert (await client.get(url, params={"client_id": key})).json()[0]["id"] == rid
        assert (
            await client.get(f"/conversations/{second}/runs", params={"client_id": key})
        ).json() == []
        assert (
            await client.get(f"/runs/{rid}", params={"conversation": second})
        ).status_code == 404
        assert (await client.get(f"/runs/{rid}", params={"conversation": first})).json()[
            "id"
        ] == rid


async def test_task_transcript_inherits_read_permission_and_paging(tmp_path):
    docs, app = setup(tmp_path)
    path = docs / "approved.md"
    path.write_text("Synthetic source")
    async with client_for(app) as client:
        store = app.state.history
        a, b = store.create("First"), store.create("Second")
        rid = store.begin(a, "Question for this run")
        store.finish(
            rid,
            "completed",
            [
                {"role": "tool", "content": "Internal fixture result"},
                {"role": "assistant", "content": "Public answer"},
            ],
            {"approved.md": "fixture"},
        )
        other = store.begin(a, "Different task")
        store.finish(other, "completed")
        url = f"/library/conversations/{a}/messages"
        page = (await client.get(url, params={"run_id": rid, "limit": 1})).json()
        assert [m["content"] for m in page] == ["Question for this run"]
        tail = (await client.get(url, params={"run_id": rid, "after": page[0]["id"]})).json()
        assert [m["content"] for m in tail] == ["Public answer"]
        assert (
            await client.get(f"/library/conversations/{b}/messages", params={"run_id": rid})
        ).status_code == 404
        path.unlink()
        assert [m["role"] for m in (await client.get(url, params={"run_id": rid})).json()] == [
            "user"
        ]
