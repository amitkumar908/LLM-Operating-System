"""Approval read models only contain scoped, non-authorizing metadata."""

from dataclasses import replace
from time import perf_counter, time
from uuid import uuid4

import pytest
from phase2_support import client_for
from test_phase3_permissions import choose, proposal

from nanobot.server import create_app


async def test_linked_history_deletes_authority_and_private_metadata():
    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        cid = app.state.history.create("Private synthetic chat")
        note = app.state.workspace / "draft.txt"
        note.write_bytes(b"one")
        pending = await proposal(c, "edit", note.name, origin=cid, content="private proposed text")
        history = await c.get(
            "/task-history", params=dict(approvals=True, conversation=cid, q="draft")
        )
        (record,) = history.json()["items"]
        scoped = (await c.get("/task-history", params={"run_id": pending["run"]})).json()
        assert [r["id"] for r in scoped["items"]] == [pending["run"]]
        assert record["decision"] == "pending" and record["origin"] == cid
        assert all(
            s not in history.text
            for s in [pending["approval"], "private proposed text", "fingerprint"]
        )
        assert (await c.get("/permissions")).json()["pending"] == 1
        assert (await c.delete("/library/conversations/" + cid)).is_success
        assert (await c.get("/task-history")).json()["items"] == []
        assert (await c.get("/permissions")).json()["pending"] == 0
        assert (await c.get("/runs/" + pending["run"] + "/approval")).status_code in (404, 410)
        assert not (await choose(c, pending)).is_success and note.read_bytes() == b"one"


@pytest.mark.parametrize(
    "outcome", ["approve", "reject", "cancel", "expired", "missing", "renamed", "changed"]
)
async def test_decision_is_distinct_from_execution(outcome):
    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        file = app.state.workspace / "draft.txt"
        file.write_bytes(b"before")
        p = await proposal(c, "edit", file.name, content="after")
        rid = p["run"]
        if outcome == "expired":
            app.state.approvals[rid] = replace(app.state.approvals[rid], expires=0)
        if outcome == "missing":
            file.unlink()
        if outcome == "renamed":
            file.rename(file.with_name("moved.txt"))
        if outcome == "changed":
            file.write_bytes(b"external edit")
        if outcome == "cancel":
            await c.post("/runs/" + rid + "/cancel")
        else:
            response = await choose(c, p, "reject" if outcome == "reject" else "approve")
            assert response.is_success == (outcome in ("approve", "reject"))
        expected = {
            "approve": ("approved", "completed"),
            "reject": ("rejected", "rejected"),
            "cancel": ("cancelled", "cancelled"),
            "expired": ("expired", "failed"),
        }.get(outcome, ("consumed", "failed"))
        result = (
            await c.get(
                "/task-history",
                params={"approvals": True, "decision": expected[0], "status": expected[1]},
            )
        ).json()
        (record,) = result["items"]
        assert record["id"] == rid and record["target"] == "draft.txt"
        assert record["finished"] and record["deadline"]
        assert (await c.get("/permissions")).json()["pending"] == 0
        assert not (await choose(c, p)).is_success
        if outcome not in {"missing", "renamed"}:
            assert file.read_bytes() == {"approve": b"after", "changed": b"external edit"}.get(
                outcome, b"before"
            )
        else:
            assert not file.exists()
            if outcome == "renamed":
                assert file.with_name("moved.txt").read_bytes() == b"before"


async def test_large_workspace_history_pagination_filters_and_isolation(tmp_path, capsys):
    folder = tmp_path / "workspace"
    folder.mkdir()
    app = create_app(workspace=folder)
    async with client_for(app) as c:
        store = app.state.history
        first, second = store.create("Alder"), store.create("Birch")
        with store.tx(True) as db:
            db.execute(
                "INSERT INTO conversation(id,title,created) VALUES('@api:private','private',0)"
            )
            db.executemany(
                "INSERT INTO run(id,conversation,status,created) VALUES(?,?,?,?)",
                [
                    (str(uuid4()), first if i % 2 else second, "completed", time())
                    for i in range(5000)
                ]
                + [(str(uuid4()), "@api:private", "completed", time())],
            )
        start = perf_counter()
        page = (await c.get("/task-history", params={"limit": 20})).json()
        elapsed = perf_counter() - start
        assert len(page["items"]) == 20 and page["more"]
        args = {
            "q": "alder",
            "conversation": first,
            "status": "completed",
            "since": 1,
            "until": time() + 60,
        }
        seen = set()
        for _ in range(25):
            result = (await c.get("/task-history", params={**args, "limit": 100})).json()
            rows = result["items"]
            assert len(rows) == 100 and all(r["conversation"] == first for r in rows)
            ids = {r["id"] for r in rows}
            assert not ids & seen
            seen |= ids
            args["before"] = rows[-1]["seq"]
        assert len(seen) == 2500 and not result["more"]
        assert not (await c.get("/task-history?q=private")).json()["items"]
        assert not (await c.get("/task-history?since=1&until=2")).json()["items"]
        assert (await c.get("/task-history?limit=101")).status_code == 422
        with capsys.disabled():
            print(f"\n5,000 saved tasks, first 20-row ASGI page {elapsed * 1000:.1f} ms")
        other = tmp_path / "other"
        other.mkdir()
        async with client_for(create_app(workspace=other)) as separate:
            assert not (await separate.get("/task-history")).json()["items"]
            assert (await separate.get("/permissions")).json()["capabilities"][
                "Create rehearsal file"
            ] == "deny"
        app.state.sessions.until = 0
        for path in ["/task-history", "/permissions", "/audit"]:
            assert (await c.get(path)).status_code == 401


async def test_external_pending_access_and_safe_audit():
    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        p = await proposal(c, "enable", "local-status")
        policy = (await c.get("/permissions")).json()
        assert policy["pending"] == 1 and policy["external"][0]["id"] == p["run"]
        assert p["approval"] not in str(policy)
        assert (await c.get("/runs/" + p["run"] + "/approval")).json()["target"] == "local-status"
        assert (await choose(c, p, "reject")).is_success
        assert not (await c.get("/permissions")).json()["external"]
        assert (await c.get("/runs/" + p["run"] + "/approval")).status_code == 404
        assert p["approval"] not in (await c.get("/audit")).text


async def test_complete_preview_and_uncertain_file_outcome(monkeypatch):
    from nanobot.api import actions

    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        text = "界" * 10922 + "AB"
        assert len(text.encode("utf8")) == 32768
        item = await proposal(c, "create", "large.txt", content=text)
        assert item["after"] == text and item["after_bytes"] == 32768
        replay = (await c.get("/runs/" + item["run"] + "/approval")).json()
        assert replay["after"] == text
        oversized = await c.post(
            "/actions", json={"operation": "create", "target": "long.txt", "content": text + "Z"}
        )
        assert oversized.status_code == 422

        def unavailable(*args):
            raise OSError("synthetic publication failure")

        monkeypatch.setattr(actions, "apply_file", unavailable)
        assert (await choose(c, item)).status_code == 503
        (row,) = (
            await c.get("/task-history", params={"decision": "approved", "status": "uncertain"})
        ).json()["items"]
        assert row["id"] == item["run"] and row["error"] == "review_required"
        assert (await choose(c, item)).status_code == 409
        assert not list(app.state.workspace.iterdir())
