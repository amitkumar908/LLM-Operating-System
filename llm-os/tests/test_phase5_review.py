"""Independent Phase 5 checks on real SQLite files and paired local endpoints."""

import asyncio
import hashlib
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from phase2_support import FixtureProvider, client_for
from test_phase5_application import new, setup

from nanobot.permissions.workspace import Workspace
from nanobot.providers.base import LLMResponse
from nanobot.session import retrieval
from nanobot.session.continuity import commit_summary, context, summary_input
from nanobot.session.import_legacy import import_file
from nanobot.session.storage import ConflictError, History


@pytest.fixture
def store(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    history = History(Workspace(root), tmp_path / "history")
    yield history
    history.close()


def check(store):
    with store.tx() as db:
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_cursor_survives_removal_of_latest_derived_message(store):
    cid = store.create("Cursor")
    mid = store.remember(cid, "retained preference", "fact")
    rid = store.begin(cid, "Choose")
    store.finish(
        rid, "completed", [{"role": "assistant", "content": "Preference"}], memory_context=True
    )
    cursor = store.page(cid)[-1]["id"]
    store.forget(cid, mid)
    store.begin(cid, "Next prompt")
    assert [m["content"] for m in store.page(cid, after=cursor)] == ["Next prompt"]


def test_filtered_pagination_continues_to_next_visible_message(store):
    cid = store.create("Pages")
    rid = store.begin(cid, "Read")
    store.finish(
        rid,
        "completed",
        [{"role": "assistant", "content": "Historical result"}],
        {"removed.md": "fixture"},
    )
    cursor = store.page(cid)[0]["id"]
    store.begin(cid, "Next")
    assert [m["content"] for m in store.page(cid, after=cursor, limit=1)] == ["Next"]


def test_forgetting_blocks_reconsolidation_from_older_inputs(store):
    cid = store.create("Retention")
    mid = store.remember(cid, "Project sentinel apricot", "fact")
    rid = store.begin(cid, "Project sentinel apricot")
    store.finish(rid, "completed", [{"role": "assistant", "content": "Saved"}], memory_context=True)
    revision, cursor, *_ = summary_input(store, cid)
    commit_summary(store, cid, revision, cursor, "Project sentinel apricot")
    store.forget(cid, mid)
    store.close()
    assert "apricot" not in str(summary_input(store, cid))
    assert "apricot" not in str(context(store, cid, "Recall project")[1])
    assert "apricot" in store.page(cid)[0]["content"]  # Original authored transcript is retained.
    assert not store.list_memory(cid)


def test_followup_reference_chain(store):
    cid = store.create("Field notes")
    path = store.boundary.root / "project_notes.txt"
    path.write_bytes(b"Launch tasks: count spools by Monday.")
    rid = store.begin(cid, "Read project_notes.txt")
    call = {
        "id": "observed",
        "type": "function",
        "function": {"name": "read_file", "arguments": json.dumps({"path": path.name})},
    }
    store.finish(
        rid,
        "completed",
        [
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "tool", "content": path.read_text(), "tool_call_id": "observed"},
        ],
        {path.name: hashlib.sha256(path.read_bytes()).hexdigest()},
    )
    for prompt in (
        "What deadline does it mention?",
        "Which tasks are pending?",
        "Summarize those tasks in two lines.",
    ):
        assert path.name in context(store, cid, prompt)[2]
    for prompt in (
        "Do not read it.",
        "Which tasks are pending for a different project?",
        "What is two plus two?",
    ):
        assert context(store, cid, prompt)[2] == prompt


async def test_saved_followup_chain_through_paired_api(tmp_path):
    from uuid import uuid4

    from nanobot.providers.base import ToolCallRequest

    provider = FixtureProvider()
    docs, app = setup(tmp_path, provider)
    body = "The deadline is Monday. Pending tasks include measuring the violet spools."
    (docs / "project_notes.txt").write_text(body, encoding="utf8")

    async def reply(messages, tools, **kwargs):
        if tools:
            assert any(tool["function"]["name"] == "read_file" for tool in tools)
            return LLMResponse(
                None,
                [ToolCallRequest(uuid4().hex, "read_file", {"path": "project_notes.txt"})],
                "tool_calls",
            )
        assert any(m["role"] == "tool" and body in m["content"] for m in messages)
        return LLMResponse(body)

    provider.chat = reply
    async with client_for(app) as c:
        url = await new(c)
        for prompt in (
            "Read project_notes.txt.",
            "What deadline does it mention?",
            "Which tasks are pending?",
            "Summarize those tasks in two lines.",
        ):
            result = await c.post(url + "/turns", json={"prompt": prompt})
            assert result.is_success, result.text
            assert (
                result.json()["read_sources"] == ["project_notes.txt"]
                and result.json()["response"] == body
            )
        archive = (await c.get(url + "/export")).json()
        assert len(archive["runs"]) == 4 and len(archive["sources"]) == 4


def test_two_readers_can_page_during_an_uncommitted_write(store):
    cid = store.create("Original")
    with store.tx(True) as writer:
        writer.execute("UPDATE conversation SET title='Draft' WHERE id=?", (cid,))
        assert store.page(cid) == []
        assert store.export(cid)["conversation"]["title"] == "Original"
    assert store.get(cid)["title"] == "Draft"


def test_shutdown_waits_for_transaction_then_blocks_reopening(store):
    entered = threading.Event()
    release = threading.Event()

    def write():
        with store.tx(True) as db:
            store.new(db, "Before shutdown")
            entered.set()
            assert release.wait(3)

    with ThreadPoolExecutor(2) as pool:
        work = pool.submit(write)
        assert entered.wait(3)
        try:
            closing = pool.submit(store.shutdown)
            with pytest.raises(TimeoutError):
                closing.result(0.05)
        finally:
            release.set()
        work.result(3)
        closing.result(3)
    with pytest.raises(ConflictError):
        store.create("Late callback")
    reopened = History(store.boundary, store.directory)
    try:
        assert [r["title"] for r in reopened.conversations()] == ["Before shutdown"]
        check(reopened)
    finally:
        reopened.close()


def test_legacy_preserves_distinct_ids_and_tool_observation(store, tmp_path):
    root = tmp_path / "legacy"
    (root / "sessions").mkdir(parents=True)
    file = root / "sessions" / "calls.jsonl"
    call = {
        "id": "tool-a",
        "type": "function",
        "function": {"name": "read_file", "arguments": '{"path":"notes.txt"}'},
    }
    rows = [
        {"role": "user", "id": "a", "content": "नमस्ते"},
        {"role": "user", "id": "b", "content": "नमस्ते"},
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {
            "role": "tool",
            "tool_call_id": "tool-a",
            "name": "read_file",
            "content": "fixture observation",
        },
    ]
    raw = b"\n".join(json.dumps(v, ensure_ascii=False).encode() for v in rows)
    file.write_bytes(raw)
    store.create("Existing conversation")
    report = import_file(store, root, "sessions/calls.jsonl")
    assert report["imported"] == 4 and report["rejected_lines"] == []
    page = store.page(report["conversation"])
    assert [m.get("legacy_id") for m in page[:2]] == ["a", "b"]
    assert page[2]["tool_calls"][0]["id"] == page[3]["tool_call_id"] == "tool-a"
    assert import_file(store, root, "sessions/calls.jsonl")["skipped"] and file.read_bytes() == raw
    store.change(report["conversation"])
    store.close()
    assert [m["title"] for m in store.conversations()] == ["Existing conversation"]
    check(store)


def test_sqlite_rejects_missing_or_cleared_text_primary_keys(store):
    with pytest.raises(sqlite3.IntegrityError), store.tx(True) as db:
        db.execute("INSERT INTO conversation(title,created) VALUES('Nameless',0)")
    cid = store.create("Stable")
    with pytest.raises(sqlite3.IntegrityError), store.tx(True) as db:
        db.execute("UPDATE conversation SET id=NULL WHERE id=?", (cid,))
    assert store.get(cid)["title"] == "Stable"
    check(store)


def test_rollback_aborted_delete_and_invalid_transition(store):
    cid = store.create("Durable")
    rid = store.begin(cid, "One")
    with pytest.raises((ValueError, sqlite3.IntegrityError)):
        store.finish(rid, "running")
    store.finish(rid, "completed", [{"role": "assistant", "content": "Two"}])
    before = store.export(cid)
    with store.tx(True) as db:
        db.execute(
            "CREATE TRIGGER stop_delete BEFORE DELETE ON message BEGIN SELECT RAISE(ABORT,'fixture fault'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        store.change(cid)
    assert store.export(cid) == before
    check(store)


def test_schema_v1_upgrade_preserves_ids_and_initializes_forgetting_floor(store):
    from contextlib import closing

    from nanobot.session.storage import SCHEMA

    store.initialize()
    path = store.path
    store.close()
    path.unlink()  # Disposable synthetic store created above.
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA + "PRAGMA user_version=1;")
        with db:
            db.execute("INSERT INTO conversation(id,title,created) VALUES('old','History',1)")
            db.execute(
                "INSERT INTO run(id,conversation,status,created,memory_context) VALUES('r','old','completed',1,2)"
            )
            db.execute(
                "INSERT INTO message(id,run,role,body) VALUES(50,'r','user',?)",
                (json.dumps({"role": "user", "content": "Old prompt"}),),
            )
    assert store.page("old")[0]["id"] == 50
    assert not summary_input(store, "old")[2]
    rid = store.begin("old", "After upgrade")
    store.finish(rid, "completed")
    assert store.page("old", after=50)[0]["id"] == 51
    with store.tx() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 7
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
    with pytest.raises(sqlite3.IntegrityError), store.tx(True) as db:
        db.execute("INSERT INTO source VALUES('missing','x','v',NULL,'x')")
    check(store)


def test_expiration_and_derived_document_forgetting_after_reopen(store):
    file = store.boundary.root / "local.md"
    file.write_bytes(b"Sentinel garnet")
    cid = store.create("Chain")
    mid = store.remember(cid, "Remember garnet", "fact")
    rid = store.begin(cid, "Review my note")
    store.finish(
        rid,
        "completed",
        [{"role": "assistant", "content": "garnet"}],
        {file.name: hashlib.sha256(file.read_bytes()).hexdigest()},
    )
    revision, cursor, *_ = summary_input(store, cid)
    commit_summary(store, cid, revision, cursor, "Sentinel garnet")
    derived = store.begin(cid, "Earlier summary?")
    store.finish(
        derived,
        "completed",
        [{"role": "assistant", "content": "Sentinel garnet"}],
        memory_context=True,
    )
    retrieval.refresh(store, [file.name])
    retrieval.remove(store, file.name)
    with store.tx(True) as db:
        db.execute("UPDATE memory SET expires=0 WHERE id=?", (mid,))
    store.close()
    assert "garnet" not in json.dumps(store.export(cid))
    assert "garnet" not in json.dumps(context(store, cid, "garnet")[1])
    assert not retrieval.search(store, "garnet")
    with store.tx() as db:
        assert not db.execute("SELECT 1 FROM source").fetchone()
        assert not db.execute("SELECT 1 FROM memory").fetchone()
    check(store)


async def test_cancel_summary_keeps_previous_cursor(tmp_path):
    provider = FixtureProvider()
    _, app = setup(tmp_path, provider)
    started = asyncio.Event()
    async with client_for(app) as c:
        url = await new(c)
        res = await c.post(url + "/turns", json={"prompt": "Earlier turn"})
        assert res.is_success
        revision, cursor, *_ = summary_input(app.state.history, url.split("/")[-1])
        commit_summary(app.state.history, url.split("/")[-1], revision, cursor, "Earlier summary")
        assert (await c.post(url + "/turns", json={"prompt": "Later turn"})).is_success

        async def stall(**kwargs):
            started.set()
            await asyncio.Event().wait()

        provider.chat = stall
        task = asyncio.create_task(c.post(url + "/consolidate"))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        memory = (await c.get(url + "/memory")).json()
        assert (
            len(memory) == 1
            and memory[0]["through_seq"] == cursor
            and memory[0]["body"] == "Earlier summary"
        )
        check(app.state.history)


def test_concurrent_memory_corrections_and_many_creations(store):
    with ThreadPoolExecutor(4) as pool:
        ids = list(pool.map(lambda i: store.create(f"Conversation {i}"), range(12)))
    assert len(set(ids)) == 12
    cid = ids[0]
    mid = store.remember(cid, "First value", "fact")

    def update(value):
        try:
            store.remember(cid, value, "fact", mid=mid, revision=1)
            return True
        except ConflictError:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(update, ["Blue value", "Green value"])) == 1
    assert store.list_memory(cid)[0]["revision"] == 2
    assert all(not store.list_memory(other) for other in ids[1:])
    check(store)


async def test_two_active_conversations_and_deletion_during_request(tmp_path):
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = []
    provider = FixtureProvider()

    async def reply(messages, **kwargs):
        calls.append(messages[-1]["content"])
        entered.set()
        await asyncio.wait_for(release.wait(), 3)
        return LLMResponse(messages[-1]["content"] + " reply")

    provider.chat = reply
    _, app = setup(tmp_path, provider)
    async with client_for(app) as client:
        a, b = await new(client, "A"), await new(client, "B")
        tasks = [
            asyncio.create_task(client.post(url + "/turns", json={"prompt": text}))
            for url, text in [(a, "alpha"), (b, "beta")]
        ]
        await asyncio.wait_for(entered.wait(), 3)
        try:
            assert len(calls) == 1  # The other conversation is queued behind the active provider.
            assert (await client.delete(a)).status_code == 204
        finally:
            release.set()
        left, right = await asyncio.gather(*tasks)
        assert left.status_code == 404 and right.is_success
        assert (await client.get(a + "/export")).status_code == 404 and "alpha" not in (
            await client.get(b + "/export")
        ).text


def test_failed_index_replacement_restores_metadata_chunks_and_postings(store):
    path = store.boundary.root / "ledger.txt"
    original = b"Start\nOriginal opaline marker."
    path.write_bytes(original)
    retrieval.refresh(store, [path.name], lines=1, overlap=0)
    previous = retrieval.search(store, "opaline")[0]["citation"]
    with store.tx(True) as db:
        db.execute(
            "CREATE TRIGGER abort_index BEFORE INSERT ON chunk WHEN new.start_line=2 BEGIN SELECT RAISE(ABORT,'fixture interruption'); END"
        )
    path.write_bytes(b"Changed\nReplacement chartreuse marker.")
    with pytest.raises(sqlite3.IntegrityError):
        retrieval.refresh(store, [path.name], lines=1, overlap=0)
    assert not retrieval.search(
        store, "opaline"
    )  # On-disk bytes changed, even though DB rolled back.
    path.write_bytes(original)
    store.close()
    assert retrieval.search(store, "opaline")[0]["citation"] == previous
    assert not retrieval.search(store, "chartreuse")
    check(store)


def test_export_snapshot_during_two_table_update(store):
    cid = store.create("Older")
    rid = store.begin(cid, "Initial prompt")
    old = store.export(cid)
    with store.tx(True) as writer:
        writer.execute("UPDATE conversation SET title='Newer' WHERE id=?", (cid,))
        store.append(writer, rid, {"role": "assistant", "content": "Completed reply"})
        writer.execute("UPDATE run SET status='completed' WHERE id=?", (rid,))
        with ThreadPoolExecutor(1) as pool:
            assert pool.submit(store.export, cid).result(2) == old
    current = store.export(cid)
    assert current["conversation"]["title"] == "Newer"
    assert (
        current["runs"][0]["status"] == "completed"
        and current["messages"][-1]["content"] == "Completed reply"
    )
    check(store)


def test_overlapping_legacy_names_and_long_source_are_scoped(tmp_path):
    for name in ("left", "right"):
        docs = tmp_path / name / "docs"
        docs.mkdir(parents=True)
        src = tmp_path / name / "legacy" / "sessions" / "old.jsonl"
        src.parent.mkdir(parents=True)
        raw = json.dumps({"role": "user", "content": name, "id": "same-id"}).encode()
        src.write_bytes(raw)
        store = History(Workspace(docs), tmp_path / "shared-app")
        try:
            imported = import_file(store, src.parent.parent, "sessions/old.jsonl")
            assert [m["content"] for m in store.page(imported["conversation"])] == [name]
            assert len(store.conversations()) == 1 and src.read_bytes() == raw
            path = docs / "long.md"
            path.write_bytes((("ordinary line\n" * 1199) + name + " endmarker").encode())
            retrieval.refresh(store, [path.name])
            hit = retrieval.search(store, "endmarker")[0]
            assert hit["end_line"] == 1200 and hit["excerpt"].endswith(name + " endmarker")
            check(store)
        finally:
            store.close()


def test_two_citation_spans_and_refresh_during_edit(store, monkeypatch):
    file = store.boundary.root / "shifts.txt"
    file.write_text("North cobalt shift\nSouth spruce shift", encoding="utf8")
    retrieval.refresh(store, [file.name], lines=1, overlap=0)
    first, second = [retrieval.search(store, q)[0] for q in ("cobalt", "spruce")]
    assert (first["start_line"], second["start_line"]) == (1, 2)
    assert retrieval.lookup(store, first["citation"])["excerpt"] == "North cobalt shift"
    file.write_text("Header\nNorth amber shift\nSouth birch shift", encoding="utf8")
    with ThreadPoolExecutor(2) as pool:
        refresh = pool.submit(retrieval.refresh, store, [file.name], lines=1, overlap=0)
        assert not retrieval.search(store, "spruce")
        refresh.result(3)
    store.close()
    for hit in (first, second):
        with pytest.raises(KeyError):
            retrieval.lookup(store, hit["citation"])
    assert retrieval.search(store, "amber")[0]["start_line"] == 2
    captured = threading.Event()
    release = threading.Event()
    read = store.boundary.read

    def pause_index_read(*args, **kwargs):
        data = read(*args, **kwargs)
        if threading.current_thread().name.startswith("index-review"):
            captured.set()
            assert release.wait(3)
        return data

    with (
        monkeypatch.context() as patch,
        ThreadPoolExecutor(1, thread_name_prefix="index-review") as pool,
    ):
        patch.setattr(store.boundary, "read", pause_index_read)
        work = pool.submit(retrieval.refresh, store, [file.name], rebuild=True)
        try:
            assert captured.wait(3)
            file.write_bytes(b"Third revision: new obsidian marker.")
            assert not retrieval.search(store, "amber")
        finally:
            release.set()
        work.result(3)
    assert not retrieval.search(store, "amber") and not retrieval.search(store, "obsidian")
    retrieval.refresh(store, [file.name])
    assert retrieval.search(store, "obsidian")[0]["start_line"] == 1
    second_file = store.boundary.root / "backup.txt"
    second_file.write_bytes(b"marker recorded separately")
    retrieval.refresh(store, [second_file.name])
    file.unlink()
    assert [h["path"] for h in retrieval.search(store, "obsidian marker")] == [second_file.name]
    retrieval.remove(store, second_file.name)
    retrieval.remove(store, file.name)
    store.close()
    assert not retrieval.search(store, "amber")
    with store.tx() as db:
        assert all(
            db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
            for table in ("chunk", "document")
        )
    check(store)
