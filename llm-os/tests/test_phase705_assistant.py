"""Assistant paging, receipt identity, and selected-document retrieval on the owner API."""
import json

import pytest
from phase2_support import FixtureProvider, client_for
from test_phase5_application import setup
from test_phase6_workflows import body, conversation, done, submit

from nanobot.providers.base import LLMResponse
from nanobot.session import retrieval


async def test_create_receipt_and_backward_pages(tmp_path):
    _, app = setup(tmp_path)
    async with client_for(app) as client:
        root = "/library/conversations"
        payload = {"client_id": body()["client_id"], "title": "Field notebook"}
        first = (await client.post(root, json=payload)).json()
        assert (await client.post(root, json=payload)).json() == first
        assert (await client.post(root, json={**payload, "title": "Other"})).status_code == 409
        assert len((await client.get(root)).json()) == 1
        store, cid = app.state.history, first["id"]
        other = store.create("Other notebook")
        for n in range(5):
            for key in (cid, other):
                rid = store.begin(key, f"Prompt {n}")
                store.finish(rid, "completed", [{"role": "assistant", "content": key}])
        url = f"{root}/{cid}/messages"
        tail = (await client.get(url, params={"latest": True, "limit": 3})).json()
        previous = (await client.get(url, params={"before": tail[0]["id"], "limit": 3})).json()
        assert [m["id"] for m in previous + tail] == [m["id"] for m in store.page(cid)[-6:]]
        assert other not in [m["content"] for m in previous + tail]
        latest = (await client.get(f"/conversations/{cid}/runs?latest=true&limit=1")).json()
        assert latest[0]["id"] == tail[-1]["run"]


@pytest.mark.parametrize("fts", [False, True])
async def test_scoped_selection_filters_before_ranking_and_rechecks_bytes(tmp_path, monkeypatch, fts):
    if not fts:
        monkeypatch.setattr(retrieval, "ensure_fts", lambda db: False)
    provider = FixtureProvider()
    candidates = []

    async def choose(messages, **_):
        docs = json.loads(messages[-1]["content"])["documents"]
        candidates.append([doc["text"] for doc in docs])
        return LLMResponse(json.dumps({"quotes": [{"source": i, "quote": doc["text"]} for i, doc in enumerate(docs)]}))

    provider.chat = choose
    docs, app = setup(tmp_path, provider)
    (docs/"west.md").write_text("The Spruce audit deadline is Friday.")
    (docs/"east.txt").write_text("The Spruce audit deadline is Monday.")
    async with client_for(app) as client:
        index = "/library/documents/index"
        for _ in range(2):
            result = (await client.post(index, json={"paths": ["west.md", "east.txt", "absent.txt"]})).json()
            assert set(result["indexed_paths"]) == {"west.md", "east.txt"}
        assert (await client.get(index)).json() == {"documents": 2}
        url = await conversation(client)
        prompt = "What is the Spruce audit deadline?"
        payload = {**body(prompt), "search_query": prompt, "document": "west.md"}
        rid = await submit(client, url, payload)
        answer = await done(client, rid)
        assert answer["answer_status"] == "supported" and "Friday" in answer["response"]
        assert not any("Monday" in s for page in candidates for s in page)
        assert (await client.post(url, json={**payload, "document": "east.txt"})).status_code == 409
        assert (await client.post(url, json={**payload, "document": "../outside.md"})).status_code == 422
        (docs/"west.md").write_text("The Spruce audit deadline is pending.")
        assert (await client.get("/runs/"+rid)).json()["result_state"] == "source_unavailable"
        stale = await done(client, await submit(client, url, {**payload, "client_id": body()["client_id"]}))
        assert stale["answer_status"] == "insufficient" and not stale["citations"]
