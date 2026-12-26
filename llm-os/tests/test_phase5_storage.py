import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from nanobot.permissions.workspace import Workspace
from nanobot.session.import_legacy import import_file
from nanobot.session.storage import ConflictError, History


@pytest.fixture
def history(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    store = History(Workspace(root), tmp_path / "app")
    yield store
    store.close()


def test_atomic_completion_restart_and_scope(history, tmp_path):
    cid = history.create("Notebook")
    rid = history.begin(cid, "First", "client-one")
    with pytest.raises(ConflictError):
        history.begin(cid, "Again", "client-one")
    with pytest.raises(KeyError):
        history.finish(rid, "completed", [{"role": "assistant", "content": "discard me"}, {}])
    assert len(history.page(cid)) == 1
    history.close()
    assert history.export(cid)["runs"][0]["status"] == "interrupted"
    with pytest.raises(ConflictError):
        history.begin(cid, "First", "client-one")
    second = history.begin(cid, "Second")
    history.finish(second, "completed", [{"role": "assistant", "content": "Done"}])
    assert [m["content"] for m in history.page(cid)] == ["First", "Second", "Done"]
    (tmp_path / "other").mkdir()
    other = History(Workspace(tmp_path / "other"), history.directory)
    try:
        assert other.conversations() == []
        with pytest.raises(KeyError):
            other.page(cid)
    finally:
        other.close()


def test_lock_contention_and_concurrent_submissions(history):
    cid = history.create("Parallel")

    def submit(i):
        try:
            return history.begin(cid, str(i))
        except ConflictError:
            return None

    with ThreadPoolExecutor(4) as pool:
        assert len([x for x in pool.map(submit, range(8)) if x]) == 1
    with history.tx(True), pytest.raises(sqlite3.OperationalError):
        history.create("Must not commit")
    assert len(history.conversations()) == 1


def test_full_database_rolls_back_partial_batch(history):
    cid = history.create("Previously committed")
    with pytest.raises(sqlite3.OperationalError) as failure:
        with history.tx(True) as db:
            pages = db.execute("PRAGMA page_count").fetchone()[0]
            db.execute(f"PRAGMA max_page_count={pages}")
            db.execute("UPDATE conversation SET title=? WHERE id=?", ("Pending", cid))
            db.execute("UPDATE conversation SET title=zeroblob(1048576) WHERE id=?", (cid,))
    assert failure.value.sqlite_errorcode == sqlite3.SQLITE_FULL
    assert history.get(cid)["title"] == "Previously committed"


def test_memory_review_expiry_forget_and_cascade(history):
    cid = history.create("Facts")
    m = history.remember(cid, "Prefer violet", "fact")
    history.remember(cid, "Prefer blue", "fact", mid=m, revision=1)
    with pytest.raises(ConflictError):
        history.remember(cid, "Outdated", "fact", mid=m, revision=1)
    with pytest.raises(ValueError):
        history.remember(cid, "My password is synthetic-only", "fact")
    with history.tx(True) as db:
        db.execute("UPDATE memory SET expires=0 WHERE id=?", (m,))
    assert history.list_memory(cid) == []
    m = history.remember(cid, "Test plan", "project")
    history.forget(cid, m)
    history.remember(cid, "Disposable", "fact")
    rid = history.begin(cid, "Read a note")
    history.finish(rid, "completed", [], {"note.txt": "fixture"})
    history.change(cid)
    with history.tx() as db:
        assert all(
            db.execute("SELECT count(*) FROM " + t).fetchone()[0] == 0
            for t in ("conversation", "run", "message", "source", "memory")
        )


def test_migration_repeat_conflicts_and_unmappable(history, tmp_path):
    sessions = tmp_path / "old/sessions"
    sessions.mkdir(parents=True)
    lines = [
        {"_type": "metadata", "key": "a", "custom": 3},
        {"role": "user", "content": "नमस्ते", "id": "one"},
        {"role": "user", "content": "नमस्ते", "id": "one"},
        {"role": "assistant", "content": "x" * 16001},
    ]
    file = sessions / "sample.jsonl"
    raw = ("\n".join(json.dumps(x) for x in lines) + '\nbad\n{"role":').encode()
    file.write_bytes(raw)
    result = import_file(history, sessions.parent, "sessions/sample.jsonl")
    assert (
        result["imported"] == 1
        and result["rejected_lines"] == [3, 4, 5, 6]
        and result["unmapped_fields_at"] == [1]
    )
    assert import_file(history, sessions.parent, "sessions/sample.jsonl")["skipped"]
    assert file.read_bytes() == raw
    (sessions / "copy.jsonl").write_bytes(raw)
    with pytest.raises(ConflictError):
        import_file(history, sessions.parent, "sessions/copy.jsonl")
    file.write_bytes(b"")
    with pytest.raises(ConflictError):
        import_file(history, sessions.parent, "sessions/sample.jsonl")
    (sessions / "empty.jsonl").write_bytes(b"")
    assert import_file(history, sessions.parent, "sessions/empty.jsonl")["imported"] == 0
    (sessions.parent / "memory").mkdir()
    (sessions.parent / "memory/MEMORY.md").write_text("Unverified legacy statement")
    c = import_file(history, sessions.parent, "memory/MEMORY.md")["conversation"]
    assert history.list_memory(c)[0]["reviewed"] == 0


def test_legacy_timestamps_integrity_and_sensitive_records(history, tmp_path):
    sessions = tmp_path / "legacy" / "sessions"
    sessions.mkdir(parents=True)
    rows = [
        {"role": "user", "content": "Testing", "timestamp": "2024-05-15T10:05:00"},
        {"role": "assistant", "content": '{"password":"synthetic-fixture"}'},
    ]
    (sessions / "sample.jsonl").write_text("\n".join(json.dumps(row) for row in rows))
    imported = import_file(history, sessions.parent, "sessions/sample.jsonl")
    assert imported["importer_version"] == 1 and imported["rejected_lines"] == [2]
    messages = history.export(imported["conversation"])["messages"]
    assert len(messages) == 1 and messages[0]["timestamp"] == rows[0]["timestamp"]
    assert not import_file(history, sessions.parent, "sessions/sample.jsonl")["imported"]


def test_backup_restore_and_active_runtime_lease(history, tmp_path):
    from contextlib import closing

    cid = history.create("Snapshot")
    rid = history.begin(cid, "User decision")
    history.finish(rid, "completed", [{"role": "assistant", "content": "Received"}])
    archived = history.export(cid)
    duplicate = History(history.boundary, history.directory)
    with pytest.raises(OSError):
        duplicate.conversations()
    destination = tmp_path / "restored"
    destination.mkdir()
    with history.tx() as db, closing(sqlite3.connect(destination / history.path.name)) as copy:
        db.backup(copy)
    restored = History(history.boundary, destination)
    try:
        assert restored.export(cid) == archived
        with restored.tx() as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not db.execute("PRAGMA foreign_key_check").fetchone()
    finally:
        restored.close()


def test_import_rolls_back_partial_work(history, tmp_path, monkeypatch):
    (tmp_path / "legacy/sessions").mkdir(parents=True)
    p = tmp_path / "legacy/sessions/data.jsonl"
    p.write_text('{"role":"user","content":"one"}\n{"role":"assistant","content":"two"}')
    append = history.append

    def interrupt(db, rid, msg):
        append(db, rid, msg)
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(history, "append", interrupt)
        with pytest.raises(RuntimeError):
            import_file(history, tmp_path / "legacy", "sessions/data.jsonl")
    assert history.conversations() == []
    assert import_file(history, tmp_path / "legacy", "sessions/data.jsonl")["imported"] == 2
