"""The owner-paired explorer reads bounded metadata and verifies the bytes it highlights."""

import json

from phase2_support import FixtureProvider, client_for
from test_phase5_application import setup
from test_phase6_workflows import body, conversation, done, submit

from nanobot.providers.base import LLMResponse


async def test_browse_budget_filters_and_legacy_limit(tmp_path):
    docs, app = setup(tmp_path)
    folder = docs / "Grouped"
    folder.mkdir()
    (docs / "credentials.json").write_text("private fixture")
    for i in range(1000):
        (folder / f"note-{i:04}.txt").write_text(str(i))
    (docs / "note-0999.txt").write_text("")
    async with client_for(app) as c:
        url = "/workspace/files"
        assert (await c.get(url, params={"path": "Grouped"})).status_code == 422

        def listing(**options):
            return c.get(url, params={"page_size": 30, **options})

        page = (await listing(path="Grouped", offset=990)).json()
        assert page["total"] == 1000 and len(page["entries"]) == 10 and not page["limited"]
        hits = (await listing(term="0999", recursive=True)).json()["entries"]
        assert {r["path"] for r in hits} == {"Grouped/note-0999.txt", "note-0999.txt"}
        assert (await listing(term="credentials", recursive=True)).json()["total"] == 0
        assert (await listing(path="../outside")).status_code == 403
        docs_only = (await listing(kind="unindexed")).json()["entries"]
        assert len(docs_only) == 1 and docs_only[0]["size"] == 0
        assert (await listing(kind="folders")).json()["entries"][0]["size"] is None


async def test_preview_exact_version_and_index_lifecycle(tmp_path):
    docs, app = setup(tmp_path)
    name = "क्षेत्र notes.md"
    path = docs / name
    text = "\n".join(["ordinary"] * 410 + ["The Atlas audit deadline is Thursday."])
    path.write_text(text, encoding="utf8")
    (docs / "large.txt").write_bytes(b"a" * 1000000)
    (docs / "broken.txt").write_bytes(b"\0binary")
    async with client_for(app) as c:
        preview = "/workspace/files/read"
        assert (
            await c.get(preview, params={"path": "broken.txt", "preview": True})
        ).status_code == 415
        data = (await c.get(preview, params={"path": "large.txt", "preview": True})).json()
        assert data["truncated"] and len(data["text"]) == 65536
        idx = "/library/documents/index"
        assert (await c.post(idx, json={"paths": [name]})).json()["changed"] == 1
        assert (await c.post(idx, json={"paths": [name]})).json()["changed"] == 0
        hit = (await c.post("/library/documents/search", json={"query": "Atlas"})).json()[0]
        params = {"path": name, "preview": True, "reference": hit["citation"]}
        assert (await c.get(preview, params={**params, "reference": "invalid"})).status_code == 409
        frame = (await c.get(preview, params=params)).json()
        assert frame["highlight"] == [hit["start_line"], hit["end_line"]]
        assert frame["first_line"] > 1
        lines = frame["text"].splitlines()
        assert (
            "\n".join(
                lines[
                    hit["start_line"] - frame["first_line"] : hit["end_line"]
                    - frame["first_line"]
                    + 1
                ]
            )
            == hit["excerpt"]
        )
        assert (await c.get(preview, params={**params, "path": "large.txt"})).status_code == 409
        path.write_text("changed", encoding="utf8")
        assert (await c.get(preview, params=params)).status_code == 409
        status_url = idx + "?details=true"
        assert (await c.get(status_url)).json()["items"][0]["status"] == "outdated"
        assert (await c.post(idx, json={"paths": [name]})).json()["changed"] == 1
        assert (await c.get(status_url)).json()["items"][0]["status"] == "indexed"
        path.rename(docs / "renamed.md")
        assert (await c.get(status_url)).json()["items"][0]["status"] == "unavailable"
        assert (await c.delete(idx, params={"path": name})).status_code == 204
        assert (docs / "renamed.md").read_text() == "changed"


async def test_pair_scope_never_admits_third_source_and_replay(tmp_path):
    provider = FixtureProvider()
    seen = []

    async def choose(messages, **_):
        items = json.loads(messages[-1]["content"])["documents"]
        seen.extend(d["text"] for d in items)
        return LLMResponse(
            json.dumps({"quotes": [{"source": i, "quote": d["text"]} for i, d in enumerate(items)]})
        )

    provider.chat = choose
    docs, app = setup(tmp_path, provider)
    for folder, day in (("west", "Friday"), ("east", "Tuesday"), ("other", "Saturday")):
        (docs / folder).mkdir()
        (docs / folder / "record.md").write_text(f"The Atlas audit deadline is {day}.")
    names = ["west/record.md", "east/record.md", "other/record.md"]
    async with client_for(app) as c:
        await c.post("/library/documents/index", json={"paths": names})
        url = await conversation(c)
        prompt = "What is the Atlas audit deadline?"
        payload = {
            **body(prompt),
            "search_query": prompt,
            "document": names[0],
            "compare_with": names[1],
        }
        rid = await submit(c, url, payload)
        answer = await done(c, rid)
        assert answer["answer_status"] == "conflicting" and len(answer["citations"]) == 2
        assert {names[0], names[1]} == {
            (await c.get("/library/documents/citation", params={"reference": ref})).json()["path"]
            for ref in answer["citations"]
        }
        assert not any("Saturday" in text for text in seen)
        assert await submit(c, url, payload) == rid
        assert (await c.post(url, json={**payload, "compare_with": names[2]})).status_code == 409
        assert (await c.post(url, json={**payload, "compare_with": names[0]})).status_code == 422
        (docs / names[1]).write_text("The Meridian audit deadline is Monday.")
        await c.post("/library/documents/index", json={"paths": [names[1]]})
        distinct = await done(
            c, await submit(c, url, {**payload, "client_id": body()["client_id"]})
        )
        assert distinct["answer_status"] == "partial" and len(distinct["citations"]) == 1
        (docs / names[1]).unlink()
        partial = await done(c, await submit(c, url, {**payload, "client_id": body()["client_id"]}))
        assert partial["answer_status"] == "partial" and len(partial["citations"]) == 1
