"""Development cases independent of the frozen evaluation documents."""

import json

import pytest
from phase2_support import FixtureProvider, client_for
from test_phase5_application import setup
from test_phase6_workflows import body, conversation, done, submit

from nanobot.providers.base import LLMResponse
from nanobot.session.grounding import answer


def assess(question, statements):
    selections = []
    for i, statement in enumerate(statements):
        hit = dict(
            document=str(i),
            citation=str(i),
            path=f"source-{i}.md",
            excerpt=statement,
            start_line=1,
            end_line=1,
        )
        selections.append((hit, statement))
    return answer(question, selections)


@pytest.mark.parametrize(
    ("question", "lines", "expected", "count"),
    [
        ("Who owns the Spruce audit?", ["The Spruce audit fee is 40 credits."], "insufficient", 0),
        (
            "Compare the Spruce audit deadlines.",
            ["The Spruce audit deadline is 12 July.", "The Spruce audit deadline is 15 July."],
            "conflicting",
            2,
        ),
        (
            "Where is the Spruce audit held?",
            [
                "The Spruce audit takes place at Reed Dock.",
                "The unrelated audit takes place at Sandy Dock.",
            ],
            "supported",
            1,
        ),
        (
            "What is the Spruce audit budget and phone number?",
            ["The Spruce audit budget is 80 credits."],
            "partial",
            1,
        ),
        (
            "What is the Spruce audit budget?",
            ["The Cedar audit budget is 90 credits. The Spruce audit was postponed."],
            "insufficient",
            0,
        ),
        (
            "Who leads the Spruce audit?",
            ["Lea leads the Spruce audit.", "Lea leads the Spruce audit."],
            "supported",
            1,
        ),
        ("Which one?", ["The Spruce audit takes place at Reed Dock."], "ambiguous", 0),
        (
            "What is the Spruce intake pressure?",
            ["The Spruce intake pressure is 90 kPa."],
            "supported",
            1,
        ),
        (
            "What is the draft Spruce audit deadline?",
            ["The draft Spruce audit deadline is 2 March.", "The Spruce audit deadline is 5 May."],
            "supported",
            1,
        ),
    ],
)
def test_development_fact_binding(question, lines, expected, count):
    status, text, evidence = assess(question, lines)
    assert status == expected and len(evidence) == count
    if expected == "partial":
        assert "phone number" in text
    if expected == "conflicting":
        assert all(line in text for line in lines)


def test_negative_statement_and_positive_statement_are_distinct():
    positive = "The Spruce audit deadline is Friday."
    negative = "The Spruce audit deadline is not Friday."
    status, text, sources = assess("What is the Spruce audit deadline?", [positive, negative])
    assert status == "conflicting" and len(sources) == 2
    assert negative in text and positive in text


def test_selector_cannot_promote_an_unselected_adjacent_sentence():
    text = "The Spruce audit budget is 10 credits. The Bay audit budget is 90 credits."
    hit = dict(
        document="id", citation="r", path="budgets.md", excerpt=text, start_line=1, end_line=1
    )
    status, _, refs = answer("What is the Spruce audit budget?", [(hit, "Bay audit budget")])
    assert status == "insufficient" and not refs


async def test_two_passages_one_source_replay_and_rechunk(tmp_path):
    provider = FixtureProvider()
    calls = []

    async def chat(messages, **kwargs):
        calls.append(1)
        items = json.loads(messages[-1]["content"])["documents"]
        return LLMResponse(
            json.dumps({"quotes": [{"source": i, "quote": d["text"]} for i, d in enumerate(items)]})
        )

    provider.chat = chat
    docs, app = setup(tmp_path, provider)
    (docs / "register.md").write_text(
        "The Spruce audit deadline is Friday.\nUnrelated note.\nLea owns the Spruce audit."
    )
    async with client_for(app) as c:
        index = "/library/documents/index"
        (
            await c.post(index, json={"paths": ["register.md"], "lines": 1, "overlap": 0})
        ).raise_for_status()
        url = await conversation(c)
        prompt = "What is the Spruce audit deadline and who owns it?"
        payload = {**body(prompt), "search_query": prompt}
        rid = await submit(c, url, payload)
        result = await done(c, rid)
        assert result["answer_status"] == "supported" and len(result["citations"]) == 2
        assert await submit(c, url, payload) == rid and len(calls) == 1
        cid = url.split("/")[2]
        exported = app.state.history.export(cid)
        assert {row["citation"] for row in exported["sources"]} == set(result["citations"])
        for ref in result["citations"]:
            hit = (await c.get("/library/documents/citation", params={"reference": ref})).json()
            assert hit["excerpt"] in result["response"]
        (
            await c.post(index, json={"paths": ["register.md"], "lines": 2, "overlap": 0})
        ).raise_for_status()
        stale = (await c.get("/runs/" + rid)).json()
        assert (
            stale["result_state"] == "source_unavailable"
            and stale["answer_status"] is None
            and not stale["citations"]
        )
        assert (await c.delete("/library/conversations/" + cid)).is_success
        with app.state.history.tx() as db:
            assert not db.execute("SELECT 1 FROM source_passage WHERE run=?", (rid,)).fetchone()


async def test_upgrade_preserves_v4_run_and_key(tmp_path):
    import sqlite3
    from contextlib import closing

    _, app = setup(tmp_path)
    async with client_for(app) as c:
        url = await conversation(c)
        data = body("Historical synthetic request")
        rid = await submit(c, url, data)
        old = await done(c, rid)
        path = app.state.history.path
    # Construct the preceding schema from this synthetic receipt database.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DROP TABLE memory_link")
        db.execute("ALTER TABLE memory DROP COLUMN source_message")
        db.execute("ALTER TABLE memory DROP COLUMN subject")
        db.execute("DROP TABLE source_passage")
        db.execute("PRAGMA user_version=4")
    _, reopened = setup(tmp_path)
    async with client_for(reopened) as c:
        assert await submit(c, url, data) == rid
        current = await done(c, rid)
        assert current["response"] == old["response"] and current["answer_status"] is None
        with reopened.state.history.tx() as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] == 7
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
