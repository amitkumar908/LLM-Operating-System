"""Read-only notice projections using a leased synthetic workspace."""

from dataclasses import replace

from fastapi import HTTPException
from phase2_support import client_for

from nanobot.api import actions
from nanobot.server import create_app


async def test_notice_projection_approval_decisions_and_expiry(tmp_path, monkeypatch):
    app = create_app(rehearsal=True, history_directory=tmp_path / "history")
    async with client_for(app) as client:

        async def notices(cursor=0):
            response = await client.get(
                "/health", params={"workspace": True, "notices_after": cursor}
            )
            assert response.is_success, response.text
            return response.json()["notices"]

        async def preview(target):
            res = await client.post(
                "/actions",
                json={"operation": "create", "target": target, "content": "PRIVATE BODY"},
            )
            assert res.is_success, res.text
            return res.json()

        first = await preview("private-name.txt")
        rows = await notices()
        assert [r["kind"] for r in rows["items"]] == ["pending"]

        async def decide(item, choice):
            return await client.post(
                "/actions/" + item["run"] + "/" + choice, json={"approval": item["approval"]}
            )

        assert (await decide(first, "approve")).is_success
        updates = await notices(rows["cursor"])
        assert [r["kind"] for r in updates["items"]] == ["accepted", "operation_completed"]
        assert not (await notices(updates["cursor"]))["items"]
        second = await preview("private-two.txt")
        assert (await decide(second, "reject")).is_success
        third = await preview("private-three.txt")
        app.state.approvals[third["run"]] = replace(app.state.approvals[third["run"]], expires=0)
        assert (await decide(third, "approve")).status_code == 410
        fourth = await preview("private-four.txt")
        original = actions.snapshot
        checks = []

        def fail_revalidation(*args, **kwargs):
            checks.append(1)
            if len(checks) == 2:
                raise HTTPException(409, "PRIVATE TRACE")
            return original(*args, **kwargs)

        monkeypatch.setattr(actions, "snapshot", fail_revalidation)
        assert not (await decide(fourth, "approve")).is_success
        snapshot = await notices()
        kinds = [r["kind"] for r in snapshot["items"]]
        assert {"expired", "rejected", "operation_failed"} <= set(kinds)
        assert all(
            secret not in str(snapshot)
            for secret in ("private-", "PRIVATE", first["approval"], app.state.sessions.token)
        )
        assert all(
            set(row) == {"seq", "run", "at", "conversation", "origin", "kind"}
            for row in snapshot["items"]
        )
        assert (await client.get("/health?workspace=true&notices_after=-1")).status_code == 422


async def test_connector_notice_replay_ownership_and_empty_restart(tmp_path):
    from phase2_support import FixtureProvider

    from nanobot.api.file_runs import invalidate

    root = tmp_path / "docs"
    root.mkdir()
    app = create_app(
        workspace=root, history_directory=tmp_path / "history", local_provider=FixtureProvider()
    )
    async with client_for(app) as client:

        async def feed():
            return (await client.get("/health?workspace=true&notices_after=0")).json()["notices"]

        async def preview():
            res = await client.post(
                "/actions", json={"operation": "enable", "target": "local-status"}
            )
            assert res.is_success, res.text
            return res.json()

        one = await preview()
        result = await client.post(
            "/actions/" + one["run"] + "/reject", json={"approval": one["approval"]}
        )
        assert result.is_success
        two = await preview()
        invalidate(app.state, two["run"], app.state.approvals[two["run"]])
        page = await feed()
        assert [r["kind"] for r in page["external"]] == [
            "pending",
            "rejected",
            "pending",
            "expired",
        ]
        assert page == await feed() and not page["items"]
        assert one["approval"] not in str(page) and "local-status" not in str(page)
        old = client.headers["Authorization"]
        paired = await client.post("/session", json={"code": app.state.sessions.code})
        assert paired.is_success
        assert (
            await client.get(
                "/health?workspace=true&notices_after=0", headers={"Authorization": old}
            )
        ).status_code == 401
        client.headers["Authorization"] = "Bearer " + paired.json()["token"]
        assert not (await feed())["external"]
    restarted = create_app(workspace=root, history_directory=tmp_path / "history")
    async with client_for(restarted) as client:
        assert not (await client.get("/health?workspace=true&notices_after=0")).json()["notices"][
            "external"
        ]
