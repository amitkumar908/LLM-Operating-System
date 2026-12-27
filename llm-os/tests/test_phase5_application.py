"""Saved-turn integration over the owner-paired production application."""

import asyncio
import json
import sqlite3
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from phase2_support import FixtureProvider, client_for, paired_client

from nanobot.agent.inference import Usage, fit
from nanobot.api.application import create_app
from nanobot.permissions.workspace import Workspace
from nanobot.providers.base import LLMResponse, ToolCallRequest
from nanobot.session import retrieval
from nanobot.session.continuity import context
from nanobot.session.storage import History


def setup(tmp_path, provider=None):
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    return docs, create_app(
        workspace=docs,
        history_directory=tmp_path / "private",
        local_provider=provider or FixtureProvider(),
    )


async def new(client, title="Research"):
    response = await client.post("/library/conversations", json={"title": title})
    assert response.status_code == 201, response.text
    return "/library/conversations/" + response.json()["id"]


async def send(client, url, prompt, **more):
    res = await client.post(url + "/turns", json={"prompt": prompt, **more})
    assert res.is_success, res.text
    return res.json()


async def test_read_followup_conversation_switch_and_persistent_restart(tmp_path):
    provider = FixtureProvider()
    seen = []

    async def reply(messages, tools, **fields):
        seen.append(messages)
        if tools:
            return LLMResponse(
                None,
                [ToolCallRequest(uuid4().hex, "read_file", {"path": "notes.txt"})],
                "tool_calls",
            )
        return LLMResponse("The marker is lilac." if messages[-1]["role"] == "tool" else "Ready.")

    provider.chat = reply
    docs, app = setup(tmp_path, provider)
    (docs / "notes.txt").write_text("The marker is lilac.")
    async with client_for(app) as c:
        url = await new(c)
        other = await new(c, "Another")
        first = await send(c, url, "Read notes.txt.")
        assert first["read_sources"] == ["notes.txt"]
        second = await send(c, url, "Summarize that in two lines.")
        assert second["read_sources"] == ["notes.txt"] and second["run_id"] != first["run_id"]
        assert len([m for m in seen[-1] if m["role"] == "tool"]) >= 2
        clarification = await send(c, other, "Summarize that in two lines.")
        assert "relative path" in clarification["response"] and not clarification["read_sources"]
        assert (await c.patch(url, json={"title": "Revised"})).status_code == 204
        (docs / "notes.txt").unlink()
        assert "unavailable" in (await send(c, url, "Read it again."))["response"]
    _, restarted = setup(tmp_path)
    async with client_for(restarted) as c:
        archive = (await c.get(url + "/export")).json()
        assert archive["conversation"]["title"] == "Revised" and len(archive["runs"]) == 3
        first = (await c.get(url + "/messages", params={"limit": 1})).json()[0]
        assert first["content"] == "Read notes.txt."
        next_page = (await c.get(url + "/messages", params={"after": first["id"]})).json()
        assert all(m["id"] > first["id"] for m in next_page)


async def test_index_turn_citations_change_rename_delete_and_missing(tmp_path):
    docs, app = setup(tmp_path)
    (docs / "notes.md").write_text("Planning\nDeparture is Thursday.")
    async with client_for(app) as c:
        url = await new(c)

        def idx(paths, **kw):
            return c.post("/library/documents/index", json={"paths": paths, **kw})

        assert (await idx(["notes.md"])).json()["changed"] == 1
        assert (await idx(["notes.md"])).json()["changed"] == 0
        result = await send(c, url, "Find the departure", search_query="departure")
        hit = result["evidence"][0]

        def resolve():
            return c.get("/library/documents/citation", params={"reference": hit["citation"]})

        assert (await resolve()).json()["excerpt"] == "Planning\nDeparture is Thursday."
        assert (await c.get(url + "/export")).json()["sources"][0]["citation"] == hit["citation"]
        (docs / "notes.md").write_text("Departure is Friday.")
        assert (await resolve()).status_code == 404
        miss = await send(c, url, "Any evidence?", search_query="departure")
        assert not miss["evidence"] and "no current supporting" in miss["response"]
        assert (await idx(["notes.md"])).json()["changed"] == 1
        assert (
            "Friday" in (await send(c, url, "Find departure", search_query="departure"))["response"]
        )
        (docs / "notes.md").rename(docs / "new.md")
        assert (await idx(["new.md"], rebuild=True)).json()["documents"] == 1
        assert "Thursday" not in (await c.get(url + "/export")).text
        assert (
            await c.delete("/library/documents/index", params={"path": "new.md"})
        ).status_code == 204
        assert (await c.post("/library/documents/search", json={"query": "departure"})).json() == []
        assert (await c.delete("/library/history")).status_code == 204
        assert (await c.get(url + "/messages")).status_code == 404


async def test_memory_updates_consolidation_failure_race_and_retention(tmp_path):
    provider = FixtureProvider()
    provider.chat = AsyncMock(return_value=LLMResponse("Acknowledged."))
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        url = await new(c)
        fact = url + "/memory"
        mid = (
            await c.post(fact, json={"category": "fact", "body": "Prefer chartreuse labels"})
        ).json()["id"]
        turn = await send(c, url, "Which labels?")
        assert turn["usage"]["selected_memory"] == 1 and "chartreuse" in str(
            provider.chat.await_args
        )
        assert (
            await c.patch(
                fact + "/" + mid,
                json={"category": "fact", "body": "Prefer blue labels", "revision": 1},
            )
        ).is_success
        assert "chartreuse" not in (await c.get(url + "/export")).text
        await send(c, url, "Ship Wednesday.")
        provider.chat.return_value = LLMResponse('{"summary":"Ship Wednesday."}')
        assert (await c.post(url + "/consolidate")).json()["updated"]
        assert not (await c.post(url + "/consolidate")).json()["updated"]
        await send(c, url, "Correction: ship Friday.")
        for malformed in ("", "broken", '{"summary":""}'):
            provider.chat.return_value = LLMResponse(malformed)
            assert not (await c.post(url + "/consolidate")).is_success
            assert any(m["body"] == "Ship Wednesday." for m in (await c.get(fact)).json())
        arrived = asyncio.Event()
        release = asyncio.Event()

        async def delayed(**kwargs):
            arrived.set()
            await release.wait()
            return LLMResponse('{"summary":"Ship Friday."}')

        provider.chat.side_effect = delayed
        task = asyncio.create_task(c.post(url + "/consolidate"))
        await asyncio.wait_for(arrived.wait(), 2)
        assert (await c.delete(fact + "/" + mid)).status_code == 204
        release.set()
        assert (await task).status_code == 409
        page = (await c.get(url + "/messages")).json()
        assert any(m["content"] == "Correction: ship Friday." for m in page)


async def test_bounded_quote_selection_and_rejection_of_fabricated_observation(tmp_path):
    provider = FixtureProvider()
    docs, app = setup(tmp_path, provider)
    (docs / "log.txt").write_text("The gate closes at sunset.")
    provider.chat = AsyncMock(
        return_value=LLMResponse('{"quotes":[{"source":0,"quote":"at sunset"}]}')
    )
    async with client_for(app) as c:
        url = await new(c)
        await c.post("/library/documents/index", json={"paths": ["log.txt"]})
        body = {
            "prompt": "When does the gate close?",
            "search_query": "gate",
            "evidence_mode": "select_quotes",
        }
        answer = (await c.post(url + "/turns", json=body)).json()
        assert answer["evidence"][0]["path"] == "log.txt" and answer["response"].endswith(
            "at sunset"
        )
        assert provider.chat.await_args.kwargs["tools"] == [] and "gate closes" in str(
            provider.chat.await_args
        )
        provider.chat.return_value = LLMResponse('{"quotes":[{"source":0,"quote":"at sunrise"}]}')
        assert (await c.post(url + "/turns", json=body)).status_code == 502
        assert "sunrise" not in (await c.get(url + "/export")).text
        provider.chat.return_value = LLMResponse('{"quotes":[]}')
        response = await c.post(url + "/turns", json=body)
        assert (
            not response.json()["evidence"]
            and "no current supporting" in response.json()["response"]
        )


async def test_concurrent_summary_versions_and_separate_content_rubric(tmp_path, monkeypatch):
    from threading import Barrier

    from nanobot.session import continuity

    barrier = Barrier(2)
    snapshot = continuity.summary_input

    def simultaneous_snapshots(*args):
        result = snapshot(*args)
        barrier.wait(timeout=3)
        return result

    monkeypatch.setattr(continuity, "summary_input", simultaneous_snapshots)
    provider = FixtureProvider()
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        url = await new(c)
        await send(c, url, "Use pier A. Inspect the clamp before launch.")
        await send(c, url, "Correction: use pier B. Assignment is still pending.")

        async def reply(**kwargs):
            return LLMResponse(
                '{"summary":"Use pier B. Inspect the clamp. Assignment is pending."}'
            )

        provider.chat = reply
        results = await asyncio.gather(c.post(url + "/consolidate"), c.post(url + "/consolidate"))
        assert sorted(r.status_code for r in results) == [200, 409]
        summaries = [m for m in (await c.get(url + "/memory")).json() if m["category"] == "summary"]
        assert len(summaries) == 1 and not summaries[0]["reviewed"]

        # The rubric scores controlled text separately from transaction success.
        def content_score(text):
            return sum(
                ["pier B" in text and "pier A" not in text, "clamp" in text, "pending" in text]
            )

        assert content_score(summaries[0]["body"]) == 3
        assert content_score("Use pier A. Inspect the clamp.") == 1


async def test_admission_and_request_replay(tmp_path):
    _, app = setup(tmp_path)
    async with client_for(app) as c:
        url = await new(c)
        rid = str(uuid4())
        await send(c, url, "A test note", client_id=rid)
        assert (
            await c.post(url + "/turns", json={"prompt": "Repeat", "client_id": rid})
        ).status_code == 409
        async with paired_client(app):
            for path in (
                url + "/export",
                url + "/messages",
                url + "/memory",
                "/library/documents/citation",
            ):
                res = await c.get(path)
                assert res.status_code == 401 and "test note" not in res.text
            assert (
                await c.post("/library/documents/search", json={"query": "test"})
            ).status_code == 401


async def test_cancel_saved_request_preserves_order_and_retry_status(tmp_path):
    provider = FixtureProvider()
    started = asyncio.Event()

    async def wait(**kwargs):
        started.set()
        await asyncio.Event().wait()

    provider.chat = wait
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        url = await new(c)
        pending = asyncio.create_task(
            c.post(url + "/turns", json={"prompt": "Cancel this fixture"})
        )
        await asyncio.wait_for(started.wait(), 3)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        archive = (await c.get(url + "/export")).json()
        assert archive["runs"][0]["status"] == "cancelled"
        assert len(archive["messages"]) == 1 and not app.state.inflight


async def test_multiple_sources_require_clarification_and_revoked_history_is_filtered(tmp_path):
    docs, app = setup(tmp_path)
    for path in ("first.txt", "second.txt"):
        (docs / path).write_text(f"Schedule details for {path}")
    async with client_for(app) as c:
        url = await new(c)
        assert (
            await c.post("/library/documents/index", json={"paths": ["first.txt", "second.txt"]})
        ).is_success
        result = await send(c, url, "Find schedules", search_query="schedule")
        assert len(result["evidence"]) == 2
        assert "relative path" in (await send(c, url, "Read it."))["response"]
        (docs / "first.txt").unlink()
        for suffix in ("/messages", "/export"):
            assert "Schedule details" not in (await c.get(url + suffix)).text
        before = app.state.history.boundary.root
        before.rename(before.with_name("disconnected"))
        before.mkdir()
        assert (await c.get(url + "/export")).status_code == 403


def test_workspace_isolation_unicode_chunking_budget_and_rollback(tmp_path):
    stores = []
    try:
        for i in range(2):
            root = tmp_path / str(i)
            root.mkdir()
            (root / "same.txt").write_text(f"alpha {i}\nβeta\nending", encoding="utf-8")
            store = History(Workspace(root), tmp_path / "app")
            stores.append(store)
            retrieval.refresh(store, ["same.txt"], lines=2, overlap=1)
            assert retrieval.search(store, "alpha")[0]["excerpt"] == f"alpha {i}\nβeta"
        first, other = stores
        ref = retrieval.search(first, "alpha")[0]["citation"]
        with pytest.raises(KeyError):
            retrieval.lookup(other, ref)
        (first.boundary.root / "bad.md").write_text("x" * 3100)
        (first.boundary.root / "a.md").write_text("transaction")
        with pytest.raises(ValueError):
            retrieval.refresh(first, ["a.md", "bad.md"])
        assert retrieval.search(first, "transaction") == []
        cid = first.create("Long")
        for number in range(24):
            run = first.begin(cid, f"Question {number} " + "z" * 90)
            first.finish(run, "completed", [{"role": "assistant", "content": "done"}])
        _, history, current, _, _, metrics = context(first, cid, "Proceed")
        system = {"role": "system", "content": "Rules"}
        window, count = fit(
            [system, *history, {"role": "user", "content": current}],
            [],
            None,
            "fixture",
            800,
            Usage(),
        )
        assert (
            count <= 800
            and window[0] == system
            and window[-1]["content"] == current
            and metrics["recent_runs"] == 16
        )
        assert "Question 23" in json.dumps(window) and "Question 0 " not in json.dumps(window)
        assert first.export(cid)["runs"] and not other.conversations()
        first.path.unlink()
        with pytest.raises(sqlite3.Error):
            first.page(cid)
    finally:
        for store in stores:
            store.close()
