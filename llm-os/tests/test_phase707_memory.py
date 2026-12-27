"""Memory Manager exercises the paired store, provider context and committed retention rules."""

import asyncio
import json
import time

from phase2_support import FixtureProvider, client_for
from test_phase5_application import new, send, setup

from nanobot.providers.base import LLMResponse
from nanobot.session.continuity import summary_input


async def test_explicit_reference_follows_source_lifecycle_and_restart(tmp_path):
    seen = []
    provider = FixtureProvider()

    async def observe(messages, **kwargs):
        seen.append(json.dumps(messages, ensure_ascii=False))
        return LLMResponse("Recorded fixture reply.")

    provider.chat = observe
    _, app = setup(tmp_path, provider)
    async with client_for(app) as c:
        src = await new(c, "Preferences")
        memory = {"category": "fact", "subject": "Language", "body": "Language preference is C++."}
        mid = (await c.post(src + "/memory", json=memory)).json()["id"]
        dst = await new(c, "Authorized new chat")
        unrelated = await new(c, "Isolated")
        dst_id = dst.split("/")[-1]
        path = src + "/memory/" + mid
        for chat in [dst, unrelated]:
            await send(c, chat, "Language preference?")
            assert "C++" not in seen[-1]
        link = {"destination": dst_id, "revision": 1}
        for _ in range(2):
            assert (await c.post(path + "/link", json=link)).status_code == 204
        assert len((await c.get(dst + "/memory")).json()) == 1
        a = await send(c, dst, "Language preference?")
        assert "C++" in seen[-1] and a["usage"]["selected_memory"] == 1
        await send(c, unrelated, "Language preference?")
        assert "C++" not in seen[-1]
        updated = {**memory, "body": "Language preference is Rust.", "revision": 1}
        res = await asyncio.gather(c.patch(path, json=updated), c.patch(path, json=updated))
        assert sorted(r.status_code for r in res) == [200, 409]
        assert (await c.delete(path, params={"revision": 1})).status_code == 409
        await send(c, dst, "Language preference?")
        assert "Rust" in seen[-1] and "C++" not in seen[-1]
        assert (await c.get("/runs/" + a["run_id"])).json()["result_state"] == "unavailable"
        assert (await c.delete(path, params={"revision": 2})).status_code == 204
        assert not summary_input(app.state.history, dst_id)[2]
        b = await send(c, dst, "Language preference?")
        assert b["usage"]["selected_memory"] == 0 and all(
            word not in seen[-1] for word in ("C++", "Rust")
        )
        assert (await c.get(unrelated + "/messages")).json()
    _, reopened = setup(tmp_path, provider)
    async with client_for(reopened) as c:
        for chat in (dst, src):
            assert (await c.get(chat + "/memory-export")).json()["records"] == []
        assert (await c.get(unrelated)).status_code == 200


async def test_retention_provenance_and_expiring_link(tmp_path):
    docs, app = setup(tmp_path)
    document = docs / "source.txt"
    document.write_text("Independent synthetic document")
    async with client_for(app) as c:
        a, b = await new(c, "Author"), await new(c, "Reader")
        turn = await send(c, a, "हिंदी project notes")
        message = (await c.get(a + "/messages")).json()[0]["id"]
        fact = {
            "body": "हिंदी project notes",
            "subject": "Preference",
            "category": "project",
            "source_message": message,
        }
        assert (await c.post(b + "/memory", json=fact)).status_code == 404
        mid = (await c.post(a + "/memory", json=fact)).json()["id"]
        path = a + "/memory/" + mid
        assert (await c.get(path + "/origin")).json()["run"] == turn["run_id"]
        assert (await c.post(a + "/memory", json=fact)).status_code == 409
        assert (
            await c.post(a + "/memory", json={**fact, "body": "A different value"})
        ).status_code == 409
        assert (
            await c.post(a + "/memory", json={**fact, "body": "api_key=synthetic-value"})
        ).status_code == 422
        assert (
            await c.post(a + "/memory", json={**fact, "subject": "password: synthetic-value"})
        ).status_code == 422
        await c.post(path + "/link", json={"destination": b.split("/")[-1], "revision": 1})
        page = (
            await c.get(
                b + "/memory-page",
                params={"origin": "linked", "term": "हिंदी", "category": "project"},
            )
        ).json()
        assert page["total"] == 1 and page["items"][0]["source_message"] == message
        export = (await c.get(b + "/memory-export")).json()
        assert export["records"][0]["body"] == fact["body"] and "synthetic-value" not in str(export)
        with app.state.history.tx(True) as db:
            db.execute("UPDATE memory SET expires=? WHERE id=?", (time.time() - 1, mid))
        assert not (await c.get(b + "/memory-export")).json()["records"]
        assert (await c.get(path + "/origin")).status_code == 404
        assert not (await c.get(a + "/memory")).json()
        mid = (await c.post(a + "/memory", json=fact)).json()["id"]
        await c.post(
            a + "/memory/" + mid + "/link", json={"destination": b.split("/")[-1], "revision": 1}
        )
        await send(c, b, "project notes")
        assert (await c.delete(a)).status_code == 204
        assert not (await c.get(b + "/memory")).json() and (await c.get(b)).status_code == 200
        assert not (await c.get(b + "/memory-export")).json()["records"]
        assert document.read_text() == "Independent synthetic document"

        from nanobot.session.import_legacy import import_file

        legacy = tmp_path / "legacy"
        (legacy / "memory").mkdir(parents=True)
        (legacy / "memory/MEMORY.md").write_text("Unreviewed workshop preference")
        imported = import_file(app.state.history, legacy, "memory/MEMORY.md")
        imported_url = "/library/conversations/" + imported["conversation"]
        record = (await c.get(imported_url + "/memory")).json()[0]
        assert not record["reviewed"]
        assert (await c.delete(imported_url + "/memory/" + record["id"])).status_code == 204
        assert import_file(app.state.history, legacy, "memory/MEMORY.md")["skipped"]
        assert not (await c.get(imported_url + "/memory-export")).json()["records"]
