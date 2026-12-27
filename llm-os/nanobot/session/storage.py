"""Owner-local SQLite history. One database and one live runtime per pinned workspace."""

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from nanobot.permissions.workspace import PROCESS, checked_stat

SCHEMA = """
CREATE TABLE conversation(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, created REAL NOT NULL, revision INTEGER NOT NULL DEFAULT 0);
CREATE TABLE run(
 seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, conversation TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
 client TEXT, status TEXT NOT NULL CHECK(status IN ('running','completed','failed','cancelled','interrupted','uncertain','imported')),
 created REAL NOT NULL, error TEXT, usage TEXT, memory_context INTEGER NOT NULL DEFAULT 0, UNIQUE(conversation,client));
CREATE UNIQUE INDEX active_run ON run(conversation) WHERE status='running';
CREATE INDEX ordered_runs ON run(conversation,seq);
CREATE TABLE message(
 id INTEGER PRIMARY KEY, run TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('user','assistant','tool')), body TEXT NOT NULL);
CREATE INDEX ordered_messages ON message(run,id);
CREATE TABLE source(
 run TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE, path TEXT NOT NULL, version TEXT NOT NULL,
 citation TEXT, path_key TEXT NOT NULL, PRIMARY KEY(run,path));
CREATE INDEX source_path ON source(path_key,run);
CREATE TABLE memory(
 id TEXT PRIMARY KEY, conversation TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
 category TEXT NOT NULL CHECK(category IN ('fact','project','summary','legacy')),
 body TEXT NOT NULL, provenance TEXT NOT NULL, reviewed INTEGER NOT NULL CHECK(reviewed IN(0,1)),
 created REAL NOT NULL, updated REAL NOT NULL, expires REAL, revision INTEGER NOT NULL DEFAULT 1,
 through_seq INTEGER NOT NULL DEFAULT 0);
CREATE INDEX scoped_memory ON memory(conversation,updated);
CREATE UNIQUE INDEX one_summary ON memory(conversation) WHERE category='summary';
CREATE TABLE import_source(
 name TEXT PRIMARY KEY, digest TEXT NOT NULL, legacy_key TEXT UNIQUE, metadata TEXT NOT NULL,
 conversation TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE);
CREATE TABLE document(id TEXT PRIMARY KEY, path TEXT NOT NULL, version TEXT NOT NULL, lines INTEGER NOT NULL, overlap INTEGER NOT NULL, path_key TEXT NOT NULL UNIQUE);
CREATE TABLE chunk(id INTEGER PRIMARY KEY, document TEXT NOT NULL REFERENCES document(id) ON DELETE CASCADE,
 start_line INTEGER NOT NULL,end_line INTEGER NOT NULL, text TEXT NOT NULL, UNIQUE(document,start_line));
"""
# Upgrade the unreleased v1 layout in one transaction, preserving externally visible IDs.
UPGRADE_2 = """
ALTER TABLE conversation ADD COLUMN context_floor INTEGER NOT NULL DEFAULT 0;
UPDATE conversation SET context_floor=coalesce((SELECT max(seq) FROM run
 WHERE conversation=conversation.id AND memory_context=2),0);
CREATE TABLE message_v2(
 id INTEGER PRIMARY KEY AUTOINCREMENT, run TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('user','assistant','tool')), body TEXT NOT NULL);
INSERT INTO message_v2(id,run,role,body) SELECT id,run,role,body FROM message ORDER BY id;
DROP TABLE message;
ALTER TABLE message_v2 RENAME TO message;
CREATE INDEX ordered_messages ON message(run,id);
CREATE TRIGGER terminal_run BEFORE UPDATE OF status ON run
WHEN old.status!='running' OR new.status NOT IN ('completed','failed','cancelled','interrupted','uncertain')
BEGIN SELECT RAISE(ABORT,'Invalid run transition'); END;
"""
SECRET = re.compile(
    r"(?i)(?:\b(?:pass(?:word|phrase)|api[ _-]?key|access[ _-]?token|client[ _-]?secret|"
    r"""refresh[ _-]?token|authorization|credential[s]?)["']?\s*(?:[:=]|\bis\b)|"""
    r"\bbearer\s+[A-Za-z0-9._/-]+|\b(?:sk-|gh[pousr]_|github_pat_|AKIA)\w{8,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|://[^/\s:@]+:[^/\s@]+@)"
)
OMITTED = "[Sensitive content omitted]"


def path_key(path):
    return os.path.normcase(path).replace(chr(92), "/")


def safe_text(value, limit=16000):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or SECRET.search(value)
    ):
        raise ValueError("Invalid, sensitive or oversized text")
    return value


def transcript(message):
    # Never persist reasoning, provider metadata, auth headers or arbitrary tool arguments.
    body = {"role": message["role"], "content": str(message.get("content") or "")[:16000]}
    if SECRET.search(body["content"]):
        body["content"] = OMITTED
    if message.get("tool_calls"):
        calls = []
        for c in message["tool_calls"]:
            fn = c["function"]
            args = json.loads(fn["arguments"])
            path = args.get("path", "")
            calls.append(
                {
                    "id": safe_text(c["id"], 256),
                    "type": "function",
                    "function": {
                        "name": safe_text(fn["name"], 120),
                        "arguments": json.dumps(
                            {"path": path} if path and not SECRET.search(path) else {}
                        ),
                    },
                }
            )
        body["tool_calls"] = calls
    for key in ("name", "tool_call_id", "timestamp", "legacy_id"):
        if key in message:
            body[key] = safe_text(message[key], 256)
    return body


class ConflictError(Exception):
    """The requested change conflicts with current committed state."""


def required(row):
    if row is None:
        raise KeyError("Record unavailable")
    return dict(row)


def add_passage_receipts(db):
    # The first citation stays on the existing source row for historical callers.
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE source_passage(
                run TEXT NOT NULL, path TEXT NOT NULL, citation TEXT NOT NULL,
                PRIMARY KEY(run,path,citation),
                FOREIGN KEY(run,path) REFERENCES source(run,path) ON DELETE CASCADE)
        """)
        db.execute("PRAGMA user_version=5")


def approval_metadata(db):
    with db:
        db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS approval_record(
                run TEXT PRIMARY KEY REFERENCES run(id) ON DELETE CASCADE,
                operation TEXT NOT NULL, target TEXT NOT NULL, destination TEXT,
                origin TEXT REFERENCES conversation(id) ON DELETE CASCADE);
            CREATE INDEX IF NOT EXISTS approval_origin ON approval_record(origin);
            CREATE TRIGGER IF NOT EXISTS erase_linked_approvals BEFORE DELETE ON conversation
            BEGIN
                DELETE FROM run WHERE id IN (SELECT run FROM approval_record WHERE origin=OLD.id);
            END;
            PRAGMA user_version=7;
        """)


def upgrade(db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    from nanobot.session import memory_manager
    from nanobot.session.run_store import migrate

    if version >= 3:
        if version == 3:
            migrate(db)
        elif version not in (4, 5, 6, 7):
            raise ConflictError("Unsupported database version")
        if version < 5:
            add_passage_receipts(db)
        if version < 6:
            memory_manager.migrate(db)
        if version < 7:
            approval_metadata(db)
        return
    if version not in (0, 1, 2):
        raise ConflictError("Unsupported database version")
    if version == 0 and db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        raise ConflictError("Existing database has no supported schema version")
    # Keep foreign keys enabled while migrating old rowid tables. SQLite permits
    # NULL in their TEXT PRIMARY KEY columns unless explicitly constrained.
    with db:
        db.executescript(
            "BEGIN IMMEDIATE;\n"
            + (SCHEMA if version == 0 else "")
            + (UPGRADE_2 if version < 2 else "")
        )
        for table, key in (
            ("conversation", "id"),
            ("memory", "id"),
            ("document", "id"),
            ("import_source", "name"),
        ):
            if db.execute(f"SELECT 1 FROM {table} WHERE {key} IS NULL LIMIT 1").fetchone():
                raise ConflictError("Database contains an unidentified record")
            for event in ("INSERT", "UPDATE"):
                db.execute(
                    f"CREATE TRIGGER {table}_key_{event} BEFORE {event} ON {table} "
                    f"WHEN NEW.{key} IS NULL BEGIN SELECT RAISE(ABORT,'Missing record identity'); END"
                )
        db.execute("PRAGMA user_version=3")
    migrate(db)
    add_passage_receipts(db)
    memory_manager.migrate(db)
    approval_metadata(db)


class History:
    def __init__(self, boundary, directory, *, allow_unselected=False):
        self.allow_unselected = allow_unselected and boundary.identity is None
        self.unselected_lease = False
        self.boundary = boundary
        self.directory = Path(directory).absolute()
        self.lock = threading.Lock()
        self.activity = threading.Condition()
        self.active_transactions = 0
        self.stopping = False
        self.lease = self.path = self.identity = None

    def initialize(self):
        try:
            self.boundary.pin()
        except FileNotFoundError:
            if not self.allow_unselected or self.boundary.identity is not None:
                raise
        with self.lock:
            if self.lease:
                if self.unselected_lease and self.boundary.identity is not None:
                    raise ConflictError("Workspace appeared. Restart to bind its history.")
                return
            root = self.boundary.root
            if self.directory.is_relative_to(root) or root.is_relative_to(self.directory):
                raise PermissionError("History needs separate application storage")
            identity = self.boundary.identity
            scope = hashlib.sha256(
                (os.path.normcase(str(root)) + (f"|{identity.st_dev}|{identity.st_ino}" if identity else "|unselected")).encode()
            ).hexdigest()
            for directory in (*reversed(self.directory.parents), self.directory):
                try:
                    checked_stat(directory)
                except FileNotFoundError:
                    directory.mkdir(mode=0o700, exist_ok=True)
                    checked_stat(directory)
            self.path = self.directory / (scope + ".sqlite3")
            lock_path = self.path.with_suffix(".lock")
            for path in (self.path, lock_path):
                if path.exists() or path.is_symlink():
                    if checked_stat(path).st_nlink != 1:
                        raise PermissionError("Invalid application storage")
            lease = lock_path.open("a+b")
            try:
                lease.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with closing(self.connect()) as db:
                    upgrade(db)
                    with db:
                        from nanobot.session.run_store import recover

                        recover(db, self.boundary)
                self.identity = checked_stat(self.path)
                self.unselected_lease = identity is None
                self.lease = lease
            except BaseException:
                lease.close()
                raise

    def connect(self):
        for parent in (*reversed(self.directory.parents), self.directory):
            checked_stat(parent)
        for suffix in ("", "-journal", "-wal", "-shm"):
            candidate = Path(str(self.path) + suffix)
            try:
                info = checked_stat(candidate)
            except FileNotFoundError:
                continue
            if (
                info.st_nlink != 1
                or not suffix
                and self.lease
                and not os.path.samestat(info, self.identity)
            ):
                raise PermissionError("Application storage identity changed")
        target = self.path.as_uri() + ("?mode=rw" if self.lease else "?mode=rwc")
        db = sqlite3.connect(target, uri=True, timeout=1)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def tx(self, write=False):
        with self.activity:
            if self.stopping:
                raise ConflictError("History runtime closed")
            self.active_transactions += 1
        try:
            self.initialize()
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        finally:
            with self.activity:
                self.active_transactions -= 1
                self.activity.notify_all()

    def shutdown(self):
        with self.activity:
            self.stopping = True
            self.activity.wait_for(lambda: self.active_transactions == 0)
        self.close()

    def close(self):
        with self.lock:
            if self.lease:
                self.lease.close()
                self.lease = None

    @staticmethod
    def new(db, title, cid=None):
        cid = cid or uuid4().hex
        db.execute(
            "INSERT INTO conversation(id,title,created) VALUES(?,?,?)",
            (cid, safe_text(title, 120), time.time()),
        )
        return cid

    def create(self, title, cid=None):
        with self.tx(True) as db:
            if cid:
                row = db.execute("SELECT title FROM conversation WHERE id=?", (cid,)).fetchone()
                if row:
                    if row[0] != title:
                        raise ConflictError("Conversation identity already used")
                    return cid
            return self.new(db, title, cid)

    def get(self, cid):
        with self.tx() as db:
            return required(db.execute("SELECT * FROM conversation WHERE id=?", (cid,)).fetchone())

    def conversations(self, after=0, limit=50):
        with self.tx() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM conversation WHERE id NOT LIKE '@%' ORDER BY created,id LIMIT ? OFFSET ?",
                    (limit, after),
                )
            ]

    def change(self, cid, title=None):
        with self.tx(True) as db:
            required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())
            if title is None:
                for row in db.execute("SELECT DISTINCT l.conversation FROM memory_link l JOIN memory m ON m.id=l.memory WHERE m.conversation=?", (cid,)).fetchall():
                    self.invalidate_memory(db,row[0])
                db.execute("DELETE FROM conversation WHERE id=?", (cid,))
            else:
                db.execute(
                    "UPDATE conversation SET title=? WHERE id=?", (safe_text(title, 120), cid)
                )

    def begin(self, cid, prompt, client=None):
        safe_text(prompt)
        rid = uuid4().hex
        with self.tx(True) as db:
            required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())
            try:
                db.execute(
                    "INSERT INTO run(id,conversation,client,status,created) VALUES(?,?,?,'running',?)",
                    (rid, cid, client, time.time()),
                )
            except sqlite3.IntegrityError as e:
                raise ConflictError("Conversation busy or client request already recorded") from e
            self.append(db, rid, {"role": "user", "content": prompt})
        return rid

    @staticmethod
    def append(db, rid, m):
        db.execute(
            "INSERT INTO message(run,role,body) VALUES(?,?,?)",
            (rid, m["role"], json.dumps(transcript(m), ensure_ascii=False)),
        )

    def finish(
        self,
        rid,
        status,
        messages=(),
        sources=None,
        usage=None,
        error=None,
        expected_revision=None,
        memory_context=False,
        citations=(),
    ):
        from nanobot.session.memory_manager import EXPIRED

        with self.tx(True) as db:
            run = required(
                db.execute("SELECT * FROM run WHERE id=? AND status='running'", (rid,)).fetchone()
            )
            if expected_revision is not None:
                revision = db.execute(
                    "SELECT revision FROM conversation WHERE id=?", (run["conversation"],)
                ).fetchone()[0]
                if revision != expected_revision:
                    raise ConflictError("Conversation changed while generating")
            if (
                memory_context
                and db.execute(
                    EXPIRED,
                    (run["conversation"], time.time()),
                ).fetchone()
            ):
                raise ConflictError("Selected memory expired")
            for m in messages:
                self.append(db, rid, m)
            for path, version in (sources or {}).items():
                if expected_revision is not None:
                    data = self.boundary.read(path, PROCESS)
                    if hashlib.sha256(data).hexdigest() != version:
                        raise ConflictError("Source changed while generating")
            references = {}
            for hit in citations:
                indexed = db.execute(
                    "SELECT 1 FROM document d JOIN chunk c ON c.document=d.id WHERE d.id=? AND d.version=? AND c.id=? AND c.start_line=? AND c.end_line=?",
                    (hit["document"], hit["version"], hit["id"],hit["start_line"],hit["end_line"]),
                ).fetchone()
                if not indexed:
                    raise ConflictError("Selected evidence changed")
                references.setdefault(hit["path"], []).append(hit["citation"])
            for path, version in (sources or {}).items():
                if not SECRET.search(path):
                    refs = list(dict.fromkeys(references.get(path, [])))
                    db.execute(
                        "INSERT INTO source VALUES(?,?,?,?,?)",
                        (rid, path, version, refs[0] if refs else None, path_key(path)),
                    )
                    db.executemany("INSERT INTO source_passage VALUES(?,?,?)",
                                   [(rid,path,ref) for ref in refs[1:]])
            db.execute(
                "UPDATE run SET status=?,usage=?,error=?,memory_context=? WHERE id=?",
                (status, json.dumps(usage or {}), error, int(memory_context), rid),
            )
            db.execute(
                "UPDATE conversation SET revision=revision+1 WHERE id=?", (run["conversation"],)
            )

    def page(self, cid, after=0, limit=50, latest=False, *, before=None, run_id=None):
        with self.snapshot(cid) as db:
            direction = "DESC" if latest else "ASC"
            upper = 2**63 - 1
            after = min(upper, max(0, after))
            low_seq = 0
            high_seq = upper
            if before is not None:
                upper = min(upper, before - 1)
            if after:
                start = db.execute(
                    "SELECT r.seq FROM message m JOIN run r ON r.id=m.run WHERE m.id=? AND r.conversation=?",
                    (after, cid),
                ).fetchone()
                low_seq = start[0] if start else 0
            if run_id is not None:
                scoped = required(db.execute("SELECT seq FROM run WHERE conversation=? AND id=?", (cid, run_id)).fetchone())
                low_seq = high_seq = scoped["seq"]
            visible = []
            # The partial unique active-run index serializes turns within this conversation.
            # Run order followed by within-run event order can seek through both B-trees.
            while len(visible) < limit:
                rows = list(
                    db.execute(
                        "SELECT m.*,r.status,r.seq FROM run r JOIN message m ON m.run=r.id "
                        "WHERE r.conversation=? AND r.seq BETWEEN ? AND ? AND m.id>? AND m.id<=? "
                        + ("AND m.role IN ('user','assistant') " if run_id is not None else "")
                        + f"ORDER BY r.seq {direction},m.id {direction} LIMIT ?",
                        (cid, low_seq, high_seq, after, upper, limit),
                    )
                )
                if not rows:
                    break
                access = self.history_access(db, {r["run"] for r in rows if r["role"] != "user"})
                for r in rows:
                    if r["role"] == "user" or access[r["run"]]:
                        message = json.loads(r["body"])
                        if run_id is not None and (message.get("tool_calls") or not message.get("content")):
                            continue
                        visible.append(
                            dict(
                                id=r["id"],
                                run=r["run"],
                                status=r["status"],
                                historical=True,
                                **message,
                            )
                        )
                        if len(visible) == limit:
                            break
                if len(rows) < limit:
                    break
                if latest:
                    upper = rows[-1]["id"] - 1
                    high_seq = rows[-1]["seq"]
                else:
                    after = rows[-1]["id"]
                    low_seq = rows[-1]["seq"]
            return list(reversed(visible)) if latest else visible

    def history_access(self, db, run_ids):
        # Batch receipt lookups below SQLite's portable variable limit. Only current
        # read permission is needed here because the transcript is explicitly historical.
        ids = list(run_ids)
        access = dict.fromkeys(ids, True)
        decisions = {}
        for offset in range(0, len(ids), 256):
            batch = ids[offset : offset + 256]
            marks = ",".join("?" for _ in batch)
            for rid, path in db.execute(
                f"SELECT run,path FROM source WHERE run IN ({marks})", batch
            ):
                if path not in decisions:
                    try:
                        self.boundary.read(path, 0, truncate=True)
                        decisions[path] = True
                    except (OSError, ValueError):
                        decisions[path] = False
                access[rid] &= decisions[path]
        return access

    def export(self, cid, *, transcript_only=False):
        with self.snapshot(cid) as db:
            conversation = required(
                db.execute("SELECT * FROM conversation WHERE id=?", (cid,)).fetchone()
            )
            rows = db.execute(
                "SELECT m.id,m.run,m.body FROM message m JOIN run r ON r.id=m.run WHERE r.conversation=? ORDER BY m.id",
                (cid,),
            )
            messages, size = [], 0
            for r in rows:
                size += len(r["body"].encode())
                if size > 8_000_000:
                    raise ValueError("Export exceeds limit; use message pages")
                messages.append(dict(id=r["id"], run=r["run"], **json.loads(r["body"])))
            access = self.history_access(db, {m["run"] for m in messages})
            visible = [m for m in messages if m["role"] == "user" or access[m["run"]]]
            if transcript_only:
                return {
                    "title": conversation["title"],
                    "historical": True,
                    "messages": [
                        {"role": m["role"], "content": m["content"]} for m in visible
                        if m["role"] in {"user", "assistant"} and m["content"] and not m.get("tool_calls")
                    ],
                }
            return {
                "conversation": conversation,
                "historical": True,
                "messages": visible,
                "runs": [
                    dict(r)
                    for r in db.execute(
                        "SELECT seq,id,conversation,client,status,created,error,usage,memory_context FROM run "
                        "WHERE conversation=? ORDER BY seq", (cid,)
                    )
                ],
                "sources": [
                    dict(r)
                    for r in db.execute(
                        "SELECT s.* FROM source s JOIN run r ON r.id=s.run WHERE r.conversation=?1 "
                        "UNION ALL SELECT s.run,s.path,s.version,p.citation,s.path_key FROM source s "
                        "JOIN source_passage p USING(run,path) JOIN run r ON r.id=s.run WHERE r.conversation=?1",
                        (cid,),
                    )
                    if access.get(r["run"])
                ],
                "memory": self.memories(db, cid),
            }

    @staticmethod
    def memories(db, cid):
        from nanobot.session.memory_manager import VISIBLE

        return [
            dict(r)
            for r in db.execute(
                "SELECT * FROM memory WHERE " + VISIBLE + " AND (expires IS NULL OR expires>?2) ORDER BY updated DESC,id",
                (cid, time.time()),
            )
        ]

    @staticmethod
    def invalidate_memory(db, cid):
        params = (cid,)
        db.execute(
            "DELETE FROM message WHERE role!='user' AND run IN (SELECT id FROM run WHERE conversation=? AND memory_context=1)",
            params,
        )
        db.execute(
            "DELETE FROM source WHERE run IN (SELECT id FROM run WHERE conversation=? AND memory_context=1)",
            params,
        )
        db.execute(
            "UPDATE run SET memory_context=2 WHERE conversation=? AND memory_context=1", params
        )
        db.execute("DELETE FROM memory WHERE conversation=? AND category='summary'", (cid,))
        db.execute(
            "UPDATE conversation SET revision=revision+1,context_floor=coalesce("
            "(SELECT max(seq) FROM run WHERE conversation=?),0) WHERE id=?",
            (cid, cid),
        )

    @contextmanager
    def snapshot(self, cid):
        from nanobot.session.memory_manager import EXPIRED, purge_expired

        # Fast path takes only a shared read transaction. If an expiry is visible,
        # purge on a writer and serve the result from that same consistent snapshot.
        with self.tx() as db:
            required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())
            if not db.execute(
                EXPIRED + " LIMIT 1",
                (cid, time.time()),
            ).fetchone():
                yield db
                return
        with self.tx(True) as db:
            required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())
            purge_expired(self,db,cid)
            yield db

    def list_memory(self, cid):
        with self.snapshot(cid) as db:
            return self.memories(db, cid)

    def remember(self, cid, body, category, expires=None, mid=None, revision=None, *, subject=None, source_message=None):
        from math import isfinite

        from nanobot.session import memory_manager as manager

        body = safe_text(body.strip(), 2000)
        subject = safe_text(subject.strip(), 120) if subject else None
        if expires is not None and not isfinite(expires):
            raise ValueError("Invalid expiry")
        if category not in {"project", "fact"} or expires is not None and expires <= time.time():
            raise ValueError("Invalid memory")
        now = time.time()
        with self.tx(True) as db:
            manager.public_chat(db, cid)
            manager.purge_expired(self,db,cid)
            manager.check_distinct(db, cid, body, subject, mid)
            if mid:
                for scope in manager.targets(db,mid):
                    manager.check_distinct(db,scope,body,subject,mid)
                    self.invalidate_memory(db,scope)
                changed = db.execute(
                    "UPDATE memory SET body=?,category=?,reviewed=1,provenance=CASE WHEN reviewed=1 THEN provenance ELSE 'owner reviewed import' END,updated=?,expires=?,subject=?,revision=revision+1 "
                    "WHERE id=? AND conversation=? AND revision=? AND category!='summary' AND (expires IS NULL OR expires>?)",
                    (body, category, now, expires, subject, mid, cid, revision, now),
                ).rowcount
                if not changed:
                    raise ConflictError("Memory changed or unavailable")
                self.invalidate_memory(db, cid)
            else:
                if (
                    db.execute(
                        "SELECT count(*) FROM memory WHERE "+manager.VISIBLE, (cid,)
                    ).fetchone()[0]
                    >= 128
                ):
                    raise ValueError("Conversation memory limit reached")
                if source_message is not None:
                    manager.origin_message(db,cid,source_message)
                mid = uuid4().hex
                db.execute(
                    "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated,expires,subject,source_message) "
                    "VALUES(?,?,?,?,?,1,?,?,?,?,?)",
                    (mid, cid, category, body, "owner reviewed user message" if source_message else "owner", now, now, expires, subject, source_message),
                )
            db.execute("UPDATE conversation SET revision=revision+1 WHERE id=?", (cid,))
        return mid

    def forget(self, cid, mid, revision=None):
        from nanobot.session.memory_manager import targets

        with self.tx(True) as db:
            if revision is not None and not db.execute('SELECT 1 FROM memory WHERE conversation=? AND id=? AND revision=?',(cid,mid,revision)).fetchone():
                raise ConflictError('Memory changed or unavailable')
            for scope in targets(db,mid):
                self.invalidate_memory(db,scope)
            if not db.execute(
                "DELETE FROM memory WHERE id=? AND conversation=?", (mid, cid)
            ).rowcount:
                raise KeyError("Memory unavailable")
            self.invalidate_memory(db, cid)

    def clear(self):
        with self.tx(True) as db:
            db.execute("DELETE FROM conversation")
            db.execute("DELETE FROM document")
