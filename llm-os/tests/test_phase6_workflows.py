"""End-to-end desktop acceptance on disposable databases and a deterministic provider."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from phase2_support import FixtureProvider, client_for
from test_phase5_application import setup

from nanobot.api import actions, execution
from nanobot.api.application import create_app
from nanobot.providers.base import LLMResponse
from nanobot.session import run_store as repo


async def conversation(client):
    res = await client.post("/library/conversations", json={"title": "Synthetic notebook"})
    res.raise_for_status()
    return "/conversations/" + res.json()["id"] + "/runs"


def body(prompt="Synthetic turn"):
    return {"prompt": prompt, "client_id": str(uuid4())}


async def submit(client, url, data):
    res = await client.post(url, json=data)
    res.raise_for_status()
    return res.json()["id"]


async def done(client, rid):
    async with asyncio.timeout(5):
        while True:
            res = await client.get("/runs/" + rid)
            res.raise_for_status()
            if res.json()["status"] not in repo.ACTIVE:
                return res.json()
            await asyncio.sleep(0.003)


async def test_admission_deduplication_identity_pagination_and_restart(tmp_path):
    provider = FixtureProvider()
    provider.chat = AsyncMock(return_value=LLMResponse("Verified reply"))
    _, app = setup(tmp_path, provider)
    data = body()
    async with client_for(app) as c:
        url = await conversation(c)
        ids = await asyncio.gather(*(submit(c, url, data) for _ in range(6)))
        assert len(set(ids)) == 1
        rid = ids[0]
        answer = await done(c, rid)
        assert answer["response"] == "Verified reply" and answer["usage"]["calls"] == 1
        assert await submit(c, url, data) == rid and provider.chat.await_count == 1
        assert (await c.post(url, json={**data, "prompt": "Different input"})).status_code == 409
        other = await submit(c, url, body(data["prompt"]))
        assert other != rid and (await done(c, other))["status"] == "completed"
        page = (await c.get(url, params={"limit": 1})).json()
        assert (await c.get(url, params={"after": page[0]["seq"]})).json()[0]["id"] == other
        assert (await c.get(url, params={"client_id": data["client_id"]})).json()[0]["id"] == rid
        events = (await c.get(f"/runs/{rid}/events")).json()
        kinds = [e["kind"] for e in events]
        assert kinds[0:2] == ["queued", "running"] and kinds[-1:] == ["completed"]
        assert (await c.get(f"/runs/{rid}/events?after=" + str(events[1]["seq"]))).json() == events[
            2:
        ]
        assert (await c.post(f"/runs/{rid}/cancel")).json()["status"] == "completed"
        assert "Synthetic turn" not in json.dumps(events)
    _, restart = setup(tmp_path, FixtureProvider())
    async with client_for(restart) as c:
        assert (await c.post(url, json=data)).json()["response"] == "Verified reply"
        assert (await c.get(f"/runs/{rid}/events")).json() == events


async def test_i10_timeout_retry_and_disconnect(tmp_path, monkeypatch):
    entered, release = asyncio.Event(), asyncio.Event()
    provider = FixtureProvider()

    async def delayed(**kwargs):
        entered.set()
        await release.wait()
        return LLMResponse("Single result")

    provider.chat = AsyncMock(side_effect=delayed)
    _, app = setup(tmp_path, provider)
    monkeypatch.setattr(execution, "REQUEST_TIMEOUT_SECONDS", 0.04)
    async with client_for(app) as c:
        payload = body()
        first = await c.post("/execute", json=payload)
        assert entered.is_set() and first.status_code == 504
        rid = first.headers["x-run-id"]
        second = asyncio.create_task(c.post("/execute", json=payload))
        await asyncio.sleep(0.008)
        release.set()
        assert (await second).json()["response"] == "Single result"
        assert (await done(c, rid))["status"] == "completed" and provider.chat.await_count == 1
        assert (await c.post("/execute", json=payload)).status_code == 410
        assert provider.chat.await_count == 1


async def test_capacity_queued_and_active_cancel_late_reply(tmp_path, monkeypatch):
    entered, cleanup = asyncio.Event(), asyncio.Event()
    provider = FixtureProvider()

    async def ignores_first_cancel(**kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await asyncio.sleep(0.025)
            cleanup.set()
            return LLMResponse("Late result")

    provider.chat = AsyncMock(side_effect=ignores_first_cancel)
    _, app = setup(tmp_path, provider)
    monkeypatch.setattr(execution, "MAX_INFLIGHT", 2)
    async with client_for(app) as c:
        url = await conversation(c)
        a = await submit(c, url, body())
        await asyncio.wait_for(entered.wait(), 3)
        queued = body()
        b = await submit(c, url, queued)
        assert b == await submit(c, url, queued)
        assert (await c.post(url, json=body())).status_code == 429
        assert len((await c.get(url)).json()) == 2
        for _ in range(2):
            assert (await c.post(f"/runs/{b}/cancel")).json()["status"] == "cancelled"
        assert "running" not in [e["kind"] for e in (await c.get(f"/runs/{b}/events")).json()]
        assert (await c.post(f"/runs/{a}/cancel")).json()["status"] == "cancelling"
        await c.post(f"/runs/{a}/cancel")
        result = await done(c, a)
        assert result["response"] is None and result["status"] == "cancelled" and cleanup.is_set()
        assert provider.chat.await_count == 1 and not app.state.runs.jobs


async def test_fifo_shutdown_isolation_and_recovery(tmp_path):
    calls = []
    entered, release = asyncio.Event(), asyncio.Event()
    provider = FixtureProvider()

    async def reply(messages, **kwargs):
        calls.append(messages[-1]["content"])
        entered.set()
        await release.wait()
        return LLMResponse("Seen")

    provider.chat = reply
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        url = await conversation(c)
        a = await submit(c, url, body("first"))
        await asyncio.wait_for(entered.wait(), 3)
        b = await submit(c, url, body("second"))
        release.set()
        await done(c, b)
        assert calls == ["first", "second"]
        assert [m["content"] for m in app.state.history.page(url.split("/")[2])] == [
            "first",
            "Seen",
            "second",
            "Seen",
        ]
        other = tmp_path / "other"
        other.mkdir()
        _, isolated = setup(other)
        async with client_for(isolated) as other_client:
            for method, suffix in [("get", ""), ("get", "/events"), ("post", "/cancel")]:
                assert (
                    await getattr(other_client, method)(f"/runs/{a}" + suffix)
                ).status_code == 404
        release.clear()
        c_run = await submit(c, url, body())
        await asyncio.sleep(0.03)
        await app.state.runs.shutdown()
        assert (await c.post(url, json=body())).status_code == 503
        assert (await done(c, c_run))["status"] == "cancelled"
        # Simulate process loss after a committed admission, before a callback can run.
        cid = url.split("/")[2]
        data = body()
        rid, _ = repo.admit(
            app.state.history, cid, data["client_id"], {"prompt": data["prompt"]}, 16, 0, None, None
        )
    for _ in range(2):
        _, restarted = setup(tmp_path)
        async with client_for(restarted) as c:
            assert (await c.post(url, json=data)).json()["status"] == "interrupted"
            assert [e["kind"] for e in (await c.get(f"/runs/{rid}/events")).json()] == [
                "queued",
                "interrupted",
            ]

async def test_connected_saved_waiter_reports_cancelled_worker(tmp_path):
    entered = asyncio.Event()
    provider = FixtureProvider()

    async def blocked(**kwargs):
        entered.set()
        await asyncio.Event().wait()

    provider.chat = blocked
    _, app = setup(tmp_path, provider)
    async with client_for(app) as client:
        url = await conversation(client)
        cid = url.split("/")[2]
        waiter = asyncio.create_task(
            client.post(f"/library/conversations/{cid}/turns", json=body())
        )
        await asyncio.wait_for(entered.wait(), 3)
        rid = (await client.get(url)).json()[0]["id"]
        assert (await client.post(f"/runs/{rid}/cancel")).is_success
        reply = await asyncio.wait_for(waiter, 3)
        assert reply.status_code == 499 and reply.headers["x-agent-error"] == "cancelled"


@pytest.mark.parametrize("choice", ["approve", "reject", "cancel", "stale", "replace", "expire"])
async def test_file_authority_and_atomic_decisions(choice, monkeypatch):
    app = create_app(rehearsal=True)
    executor = Mock(wraps=actions.apply_file)
    monkeypatch.setattr(actions, "apply_file", executor)
    async with client_for(app) as c:
        target = app.state.workspace / "draft.txt"
        target.write_bytes(b"draft")
        headers = {"Idempotency-Key": str(uuid4())}
        data = {"operation": "edit", "target": target.name, "content": "approved"}
        p = (await c.post("/actions", json=data, headers=headers)).json()
        rid = p["run"]
        assert (await c.post("/actions", json=data, headers=headers)).json()["run"] == rid
        assert (await c.get(f"/runs/{rid}/approval")).json()["before"] == "draft"
        receipt = {"approval": p["approval"]}
        if choice == "cancel":
            await c.post(f"/runs/{rid}/cancel")
        elif choice == "stale":
            target.write_bytes(b"changed")
        elif choice == "replace":
            replacement = app.state.workspace / "replacement.txt"
            replacement.write_bytes(b"draft")
            replacement.replace(target)
        elif choice == "expire":
            from dataclasses import replace

            app.state.approvals[rid] = replace(app.state.approvals[rid], expires=0)
        endpoint = f"/actions/{rid}/" + ("reject" if choice == "reject" else "approve")
        results = await asyncio.gather(
            c.post(endpoint, json=receipt), c.post(endpoint, json=receipt)
        )
        if choice == "approve":
            assert sorted(r.status_code for r in results) == [200, 409]
        assert executor.call_count == int(choice == "approve")
        state = (await done(c, rid))["status"]
        assert state == {"approve": "completed", "reject": "rejected", "cancel": "cancelled"}.get(
            choice, "failed"
        )
        assert target.read_bytes() == {"approve": b"approved", "stale": b"changed"}.get(
            choice, b"draft"
        )
        assert list(app.state.workspace.iterdir()) == [target]


@pytest.mark.parametrize("when", ["before_intent", "before_publish", "after_publish", "ambiguous"])
async def test_file_crash_reconciliation_is_idempotent(when, monkeypatch):
    identifier = str(uuid4())
    app = create_app(rehearsal=True, rehearsal_id=identifier)
    async with client_for(app) as c:
        request = {"operation": "create", "target": "new.txt", "content": "verified"}
        headers = {"Idempotency-Key": str(uuid4())}
        item = (await c.post("/actions", json=request, headers=headers)).json()
        rid = item["run"]
        if when != "before_intent":

            def loss(*args):
                # Derive the exact crash image from the production committed intent.
                if when != "before_publish":
                    (app.state.workspace / "new.txt").write_bytes(
                        b"verified" if when == "after_publish" else b"other"
                    )
                raise SystemExit("simulated process loss")

            with monkeypatch.context() as patch:
                patch.setattr(actions, "apply_file", loss)
                with pytest.raises(SystemExit):
                    await c.post(f"/actions/{rid}/approve", json={"approval": item["approval"]})
        original = {p.name: p.read_bytes() for p in app.state.workspace.iterdir()}
    expected = {"before_intent": "interrupted", "after_publish": "completed"}.get(when, "uncertain")
    for _ in range(2):
        restarted = create_app(rehearsal=True, rehearsal_id=identifier)
        async with client_for(restarted) as c:
            row = await done(c, rid)
            assert row["status"] == expected
            assert (await c.post("/actions", json=request, headers=headers)).json() == {
                "run": rid,
                "status": expected,
            }
            assert (
                await c.post(f"/actions/{rid}/approve", json={"approval": item["approval"]})
            ).status_code == 409
            assert {p.name: p.read_bytes() for p in restarted.state.workspace.iterdir()} == original
            assert [e["kind"] for e in (await c.get(f"/runs/{rid}/events")).json()].count(
                expected
            ) == 1


async def test_extract_evidence_missing_information_and_stale_citations(tmp_path):
    provider = FixtureProvider()

    async def select(messages, **kwargs):
        passages = json.loads(messages[-1]["content"])["documents"]
        return LLMResponse(json.dumps({"quotes": [{"source": 0, "quote": passages[0]["text"]}]}))

    provider.chat = select
    docs, app = setup(tmp_path, provider)
    (docs / "plan.txt").write_text("The alder inspection occurs on Tuesday.")
    async with client_for(app) as c:
        url = await conversation(c)
        assert (await c.post("/library/documents/index", json={"paths": ["plan.txt"]})).is_success

        async def ask(query):
            rid = await submit(c, url, {**body(query), "search_query": query})
            return await done(c, rid)

        found = await ask("When is the alder inspection?")
        assert "Tuesday" in found["response"] and len(found["citations"]) == 1
        ref = found["citations"][0]
        assert (await c.get("/library/documents/citation", params={"reference": ref})).json()[
            "excerpt"
        ] in found["response"]
        missing = await ask("Who runs the alder inspection?")
        assert "no current supporting excerpt" in missing["response"] and missing["citations"] == []
        (docs / "plan.txt").write_text("Changed")
        assert (await c.get("/runs/" + found["id"])).json()["response"] is None
        assert (
            await c.get("/library/documents/citation", params={"reference": ref})
        ).status_code == 404


async def test_all_frozen_missing_questions_with_nonempty_candidates(tmp_path):
    root = Path(__file__).resolve().parents[1] / "evals" / "p5_review"
    provider = FixtureProvider()

    async def overly_eager(messages, **kwargs):
        docs = json.loads(messages[-1]["content"])["documents"]
        return LLMResponse(
            json.dumps({"quotes": [{"source": 0, "quote": docs[0]["text"].splitlines()[0]}]})
        )

    provider.chat = overly_eager
    docs, app = setup(tmp_path, provider)
    corpus = json.loads((root / "documents.json").read_text(encoding="utf8"))
    for path, text in corpus.items():
        p = docs / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf8")
    pending = []
    for split in ["development", "confirmation"]:
        pending.extend(
            row["query"]
            for row in json.loads((root / (split + ".json")).read_text(encoding="utf8"))
            if not row["relevant"]
        )
    assert len(pending) == 24  # Twelve missing-information questions in each frozen split.
    async with client_for(app) as c:
        paths = list(corpus)
        for i in range(0, len(paths), 32):
            (
                await c.post(
                    "/library/documents/index",
                    json={"paths": paths[i : i + 32]},
                )
            ).raise_for_status()
        url = await conversation(c)
        for query in pending:
            assert (await c.post("/library/documents/search", json={"query": query})).json()
            rid = await submit(c, url, {**body(query), "search_query": query})
            result = await done(c, rid)
            assert (
                result["status"] == "completed"
                and "no current supporting excerpt" in result["response"]
            )
            assert not result["citations"]


async def test_failed_replacement_preserves_bytes_and_consumes_receipt(monkeypatch):
    app = create_app(rehearsal=True)
    async with client_for(app) as c:
        target = app.state.workspace / "plan.txt"
        target.write_bytes(b"original")
        item = (
            await c.post(
                "/actions",
                json={"operation": "edit", "target": "plan.txt", "content": "replacement"},
            )
        ).json()
        with monkeypatch.context() as patch:
            original = Path.replace

            def fail(source, dest):
                if dest == target:
                    raise PermissionError("Synthetic sharing failure")
                return original(source, dest)

            patch.setattr(Path, "replace", fail)
            result = await c.post(
                "/actions/" + item["run"] + "/approve", json={"approval": item["approval"]}
            )
        assert result.status_code == 403
        assert (await done(c, item["run"]))["status"] == "uncertain"
        assert list(target.parent.iterdir()) == [target] and target.read_bytes() == b"original"
        assert (
            await c.post(
                "/actions/" + item["run"] + "/approve", json={"approval": item["approval"]}
            )
        ).status_code == 409


async def test_db_racing_writers_one_admission(tmp_path):
    _, app = setup(tmp_path)
    async with client_for(app) as c:
        cid = (await conversation(c)).split("/")[2]
        store = app.state.history
        key = str(uuid4())
        args = (store, cid, key, {"prompt": "same"}, 16, 0, None, None)
        entries = await asyncio.gather(*(asyncio.to_thread(repo.admit, *args) for _ in range(6)))
        assert len({rid for rid, _ in entries}) == 1 and sum(created for _, created in entries) == 1


async def test_queue_deadline_and_terminal_transition_guard(tmp_path):
    import sqlite3

    _, app = setup(tmp_path)
    async with client_for(app) as c:
        url = await conversation(c)
        agent = app.state.agent
        # Hold the real serialization lock past the task's deadline.
        agent.limits = agent.limits.model_copy(update={"task_seconds": 0.04})
        async with agent._processing_lock:
            rid = await submit(c, url, body())
            result = await done(c, rid)
        assert result["started"] is None and result["error"] == "timeout"
        with pytest.raises(sqlite3.IntegrityError), app.state.history.tx(True) as db:
            db.execute("UPDATE run SET status='completed' WHERE id=?", (rid,))


async def test_missing_model_replays_saved_result(tmp_path):
    docs, app = setup(tmp_path)
    async with client_for(app) as c:
        url = await conversation(c)
        payload = body()
        assert (await done(c, await submit(c, url, payload)))["response"] == "fixture"
    restart = create_app(workspace=docs, history_directory=tmp_path / "private")
    async with client_for(restart) as c:
        assert (await c.post(url, json=payload)).json()["response"] == "fixture"
        assert (await c.post(url, json=body())).status_code == 503
