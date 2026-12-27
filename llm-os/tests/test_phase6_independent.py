"""Independent Phase 6 review using the paired API, real SQLite and synthetic content."""

import asyncio
import sqlite3
import threading
from uuid import uuid4

import pytest
from phase2_support import FixtureProvider, client_for
from test_phase5_application import setup
from test_phase6_workflows import body, conversation, done, submit

from nanobot.providers.base import LLMResponse
from nanobot.providers.errors import Failure, InferenceError
from nanobot.session import continuity, retrieval
from nanobot.session import run_store as repo


async def test_detached_duplicate_waiter_does_not_cancel_origin(tmp_path):
    started, release = asyncio.Event(), asyncio.Event()
    calls = []
    provider = FixtureProvider()

    async def chat(**kwargs):
        calls.append(1)
        started.set()
        await release.wait()
        return LLMResponse("Original reply")

    provider.chat = chat
    _, app = setup(tmp_path, provider)
    async with client_for(app) as client:
        url = await conversation(client)
        payload = body()
        rid = await submit(client, url, payload)
        await asyncio.wait_for(started.wait(), 3)
        duplicate = asyncio.create_task(
            client.post("/library" + url.replace("/runs", "/turns"), json=payload)
        )
        await asyncio.sleep(0.02)
        duplicate.cancel()
        with pytest.raises(asyncio.CancelledError):
            await duplicate
        release.set()
        assert (await done(client, rid))["response"] == "Original reply"
        assert calls == [1]


async def test_rechunked_result_cannot_advertise_dead_citation(tmp_path):
    import json

    provider = FixtureProvider()

    async def chat(messages, **kwargs):
        doc = json.loads(messages[-1]["content"])["documents"][0]
        return LLMResponse(
            json.dumps({"quotes": [{"source": 0, "quote": doc["text"].splitlines()[0]}]})
        )

    provider.chat = chat
    docs, app = setup(tmp_path, provider)
    (docs / "days.txt").write_text("The tide survey begins on Monday.\nDock closure follows.")
    async with client_for(app) as client:
        url = await conversation(client)
        index = "/library/documents/index"
        (await client.post(index, json={"paths": ["days.txt"]})).raise_for_status()
        rid = await submit(
            client, url, {**body("When does the tide survey begin?"), "search_query": "tide survey"}
        )
        row = await done(client, rid)
        assert row["citations"]
        (
            await client.post(index, json={"paths": ["days.txt"], "lines": 1, "overlap": 0})
        ).raise_for_status()
        assert (
            await client.get(
                "/library/documents/citation", params={"reference": row["citations"][0]}
            )
        ).status_code == 404
        current = (await client.get("/runs/" + rid)).json()
        assert current["response"] is None and not current["citations"]


@pytest.mark.parametrize("phase", ["context", "retrieval", "persistence"])
async def test_owned_thread_cancellation(phase, tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    _, app = setup(tmp_path)
    async with client_for(app) as client:
        url = await conversation(client)
        owner, fn = {
            "context": (continuity, "context"),
            "retrieval": (retrieval, "search"),
            "persistence": (app.state.history, "finish"),
        }[phase]
        original = getattr(owner, fn)

        def hold(*args, **kwargs):
            entered.set()
            assert release.wait(4)
            return original(*args, **kwargs)

        monkeypatch.setattr(owner, fn, hold)
        data = body("Synthetic receipt")
        if phase == "retrieval":
            data["search_query"] = "fixture"
        rid = await submit(client, url, data)
        try:
            assert await asyncio.to_thread(entered.wait, 3)
            results = await asyncio.gather(*(client.post(f"/runs/{rid}/cancel") for _ in range(3)))
            assert all(r.json()["status"] == "cancelling" for r in results)
            assert rid in app.state.runs.jobs
        finally:
            release.set()
        row = await done(client, rid)
        assert row["status"] == "cancelled" and row["response"] is None
        assert await submit(client, url, data) == rid
        events = (await client.get(f"/runs/{rid}/events")).json()
        assert sum(e["kind"] == "cancelled" for e in events) == 1
        assert not app.state.history.active_transactions


async def test_phase6_identity_scope_failure_and_deletion(tmp_path):
    provider = FixtureProvider()
    calls = []

    async def fail(**kwargs):
        calls.append(1)
        raise InferenceError(Failure.UNAVAILABLE)

    provider.chat = fail
    _, app = setup(tmp_path, provider)
    data = body("CONFIDENTIAL-SYNTHETIC-MARK")
    ids = []
    for n in range(2):
        if n:
            other = tmp_path / "second"
            other.mkdir()
            _, app = setup(other, provider)
        async with client_for(app) as c:
            retained = []
            for _ in range(2):
                url = await conversation(c)
                rid = await submit(c, url, data)
                ids.append(rid)
                assert (await done(c, rid))["status"] == "failed"
                assert await submit(c, url, data) == rid
                events = (await c.get(f"/runs/{rid}/events")).json()
                assert events[-1]["kind"] == "failed" and data["prompt"] not in str(events)
                retained.append((url, rid))
            for url, rid in retained:
                assert await submit(c, url, data) == rid
                cid = url.split("/")[2]
                assert (await c.delete("/library/conversations/" + cid)).is_success
                for suffix in ("", "/events"):
                    assert (await c.get("/runs/" + rid + suffix)).status_code == 404
                with app.state.history.tx() as db:
                    for table in ("run_event", "message"):
                        assert not db.execute(
                            f"SELECT 1 FROM {table} WHERE run=?", (rid,)
                        ).fetchone()
    assert len(set(ids)) == len(calls) == 4


async def test_all_sql_state_edges_and_atomic_recovery(tmp_path):
    _, app = setup(tmp_path)
    async with client_for(app) as c:
        cid = (await conversation(c)).split("/")[2]
        store = app.state.history
        # Independent copy of the expected public state contract.
        edges = {
            "queued": "running awaiting_approval cancelled interrupted failed",
            "awaiting_approval": "running cancelled rejected failed interrupted",
            "running": "completed failed cancelling cancelled interrupted uncertain",
            "cancelling": "cancelled uncertain interrupted",
        }
        for src in repo.ACTIVE + repo.TERMINAL:
            for dst in repo.ACTIVE + repo.TERMINAL:
                rid = uuid4().hex
                with store.tx(True) as db:
                    db.execute(
                        "INSERT INTO run(id,conversation,status,created) VALUES(?,?,?,0)",
                        (rid, cid, src),
                    )
                    if dst in edges.get(src, "").split():
                        db.execute("UPDATE run SET status=? WHERE id=?", (dst, rid))
                    else:
                        with pytest.raises(sqlite3.IntegrityError):
                            db.execute("UPDATE run SET status=? WHERE id=?", (dst, rid))
                    db.execute("DELETE FROM run WHERE id=?", (rid,))
        ids = []
        for state in (
            "queued",
            "running",
            "awaiting_approval",
            "cancelling",
            "completed",
            "failed",
        ):
            cid = (await conversation(c)).split("/")[2]
            rid = uuid4().hex
            ids.append((rid, state))
            with store.tx(True) as db:
                db.execute(
                    "INSERT INTO run(id,conversation,status,created) VALUES(?,?,?,0)",
                    (rid, cid, state),
                )
        with pytest.raises(RuntimeError), store.tx(True) as db:
            repo.recover(db, store.boundary)
            raise RuntimeError("Injected interruption before commit")
        with store.tx() as db:
            assert all(
                db.execute("SELECT status FROM run WHERE id=?", (rid,)).fetchone()[0] == s
                for rid, s in ids
            )
    for _ in range(2):
        _, app = setup(tmp_path)
        async with client_for(app) as c:
            for rid, s in ids:
                assert (await c.get("/runs/" + rid)).json()["status"] == (
                    s if s in repo.TERMINAL else "interrupted"
                )
                events = (await c.get("/runs/" + rid + "/events")).json()
                assert len(events) == int(s not in repo.TERMINAL)


async def test_temporary_key_retirement(tmp_path, monkeypatch):
    _, app = setup(tmp_path)
    payload = body()
    async with client_for(app) as c:
        a = await c.post("/execute", json=payload)
        assert a.is_success
        assert (await c.post("/execute", json=payload)).status_code == 410
        with app.state.history.tx(True) as db:
            db.execute("UPDATE run SET created=created-86401 WHERE id=?", (a.headers["x-run-id"],))
        b = await c.post("/execute", json=payload)
        assert b.is_success and b.headers["x-run-id"] != a.headers["x-run-id"]
        assert (await c.get(a.headers["location"])).status_code == 404


@pytest.mark.parametrize("stage", ["retry_scheduled", "tool_started"])
async def test_cancel_before_retry_or_tool_completion(tmp_path, monkeypatch, stage):
    from nanobot.agent.tools.registry import ToolRegistry
    from nanobot.providers.base import ToolCallRequest

    calls = []
    stopped = asyncio.Event()
    provider = FixtureProvider()

    async def chat(**kwargs):
        calls.append(1)
        if stage == "retry_scheduled":
            raise InferenceError(Failure.UNAVAILABLE, temporary=True, retry_after=1)
        return LLMResponse(
            None,
            [ToolCallRequest("call", "read_file", {"path": "proof.txt"})],
            finish_reason="tool_calls",
        )

    async def hold_tool(*args):
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    monkeypatch.setattr(ToolRegistry, "execute", hold_tool)
    provider.chat = chat
    docs, app = setup(tmp_path, provider)
    (docs / "proof.txt").write_text("Synthetic proof.")
    async with client_for(app) as client:
        url = await conversation(client)
        assert (await client.post("/runs/" + str(uuid4()) + "/cancel")).status_code == 404
        assert not (await client.get(url)).json()
        rid = await submit(client, url, body("Read proof.txt"))
        async with asyncio.timeout(4):
            while stage not in [
                e["kind"] for e in (await client.get(f"/runs/{rid}/events")).json()
            ]:
                await asyncio.sleep(0.005)
        await client.post(f"/runs/{rid}/cancel")
        assert (await done(client, rid))["status"] == "cancelled"
        assert len(calls) == 1 and not app.state.runs.jobs
        events = (await client.get(f"/runs/{rid}/events")).json()
        assert events[-1]["kind"] == "cancelled" and "tool_completed" not in [
            e["kind"] for e in events
        ]
        if stage == "tool_started":
            assert stopped.is_set()


async def test_busy_conversation_cannot_overtake_admitted_peer(tmp_path):
    provider = FixtureProvider()
    seen = []

    async def chat(messages, **kwargs):
        seen.append(messages[-1]["content"])
        return LLMResponse("Recorded")

    provider.chat = chat
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        busy, peer = await conversation(c), await conversation(c)
        async with app.state.agent._processing_lock:
            ids = [
                await submit(c, url, body(prompt))
                for url, prompt in ((busy, "one"), (busy, "two"), (peer, "peer"), (busy, "three"))
            ]
        for rid in ids:
            assert (await done(c, rid))["status"] == "completed"
        assert seen == ["one", "two", "peer", "three"]

        async def replay():
            events = []
            after = 0
            while True:
                page = (await c.get(f"/runs/{ids[2]}/events?after={after}&limit=1")).json()
                if not page:
                    return events
                event = page[0]
                assert event["seq"] > after and event["run"] == ids[2]
                assert set(event) == {"run", "seq", "kind", "at"}
                events.append(event)
                after = event["seq"]

        a, b = await asyncio.gather(replay(), replay())
        assert a == b and a[0]["kind"] == "queued" and a[-1]["kind"] == "completed"


async def test_provider_failure_after_cancellation(tmp_path):
    provider = FixtureProvider()
    entered = asyncio.Event()
    calls = []

    async def fail_on_cancel(**kwargs):
        entered.set()
        calls.append(1)
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise InferenceError(Failure.UNAVAILABLE) from None

    provider.chat = fail_on_cancel
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        url = await conversation(c)
        rid = await submit(c, url, body())
        await asyncio.wait_for(entered.wait(), 2)
        assert (await c.post(f"/runs/{rid}/cancel")).json()["status"] == "cancelling"
        row = await done(c, rid)
        assert row["status"] == "cancelled" and row["response"] is None
        kinds = [e["kind"] for e in (await c.get(f"/runs/{rid}/events")).json()]
        assert kinds[-1:] == ["cancelled"] and "failed" not in kinds and len(calls) == 1
