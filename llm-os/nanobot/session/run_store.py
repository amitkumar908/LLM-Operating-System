"""Durable desktop run lifecycle in the workspace's leased History database."""

import hashlib
import json
import time
from uuid import uuid4

from nanobot.permissions.workspace import PROCESS
from nanobot.session.storage import ConflictError, required, safe_text

ACTIVE = ("queued", "running", "awaiting_approval", "cancelling")
TERMINAL = ("completed", "failed", "cancelled", "rejected", "interrupted", "uncertain", "imported")
EDGES = {
    "queued": ("running", "awaiting_approval", "cancelled", "interrupted", "failed"),
    "running": ("completed", "failed", "cancelling", "cancelled", "interrupted", "uncertain"),
    "awaiting_approval": ("running", "cancelled", "interrupted", "rejected", "failed"),
    "cancelling": ("cancelled", "uncertain", "interrupted"),
}
RESERVED = "@"
TEMPORARY_RETENTION = 24 * 3600
CLOCK = "(julianday('now')-2440587.5)*86400.0"


def migrate(db):
    # Replace the v3 CHECK constraint while preserving every parent/child identity.
    # Only the lease holder may open the migration connection.
    db.execute("PRAGMA foreign_keys=OFF")
    states = ",".join(repr(s) for s in ACTIVE + TERMINAL)
    legal = " OR ".join(
        f"(OLD.status='{src}' AND NEW.status IN {targets!r})" for src, targets in EDGES.items()
    )
    try:
        with db:
            db.executescript(f"""
                BEGIN IMMEDIATE;
                CREATE TABLE run_v4(
                  seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
                  conversation TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
                  client TEXT, status TEXT NOT NULL CHECK(status IN ({states})), created REAL NOT NULL,
                  error TEXT, usage TEXT, memory_context INTEGER NOT NULL DEFAULT 0,
                  fingerprint TEXT, deadline REAL, started REAL, finished REAL, provider TEXT, model TEXT,
                  UNIQUE(conversation,client));
                INSERT INTO run_v4(seq,id,conversation,client,status,created,error,usage,memory_context)
                  SELECT seq,id,conversation,client,status,created,error,usage,memory_context FROM run;
                DROP TABLE run;
                ALTER TABLE run_v4 RENAME TO run;
                CREATE UNIQUE INDEX active_run ON run(conversation) WHERE status IN ('running','cancelling');
                CREATE INDEX ordered_runs ON run(conversation,seq);
                CREATE INDEX active_status ON run(status);
                CREATE INDEX temporary_age ON run(created) WHERE conversation GLOB '@api:*';
                CREATE TABLE run_event(seq INTEGER PRIMARY KEY AUTOINCREMENT,
                  run TEXT NOT NULL REFERENCES run(id) ON DELETE CASCADE, kind TEXT NOT NULL, at REAL NOT NULL);
                CREATE INDEX run_event_cursor ON run_event(run,seq);
                CREATE TABLE file_intent(run TEXT PRIMARY KEY NOT NULL REFERENCES run(id) ON DELETE CASCADE,
                  operation TEXT NOT NULL, target TEXT NOT NULL, destination TEXT,
                  before_hash TEXT, after_hash TEXT NOT NULL, device TEXT, inode TEXT);
                CREATE TRIGGER terminal_run BEFORE UPDATE OF status ON run WHEN NOT ({legal})
                  BEGIN SELECT RAISE(ABORT,'Invalid run transition'); END;
                CREATE TRIGGER submit_event AFTER INSERT ON run WHEN NEW.fingerprint IS NOT NULL
                  BEGIN INSERT INTO run_event(run,kind,at) VALUES(NEW.id,NEW.status,NEW.created); END;
                CREATE TRIGGER transition_event AFTER UPDATE OF status ON run
                  BEGIN
                    UPDATE run SET started=CASE WHEN NEW.status='running' THEN {CLOCK} ELSE started END,
                      finished=CASE WHEN NEW.status IN {TERMINAL!r} THEN {CLOCK} ELSE finished END
                      WHERE id=NEW.id;
                    INSERT INTO run_event(run,kind,at) VALUES(NEW.id,NEW.status,{CLOCK});
                  END;
            """)
            if db.execute("PRAGMA foreign_key_check").fetchone():
                raise ConflictError("Invalid history relationships")
            db.execute("PRAGMA user_version=4")
    finally:
        db.execute("PRAGMA foreign_keys=ON")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reconcile(boundary, row):
    """Recognize the approved postcondition. Never dispatch an effect during recovery."""

    try:
        target = row["destination"] or row["target"]
        data = boundary.read(target, PROCESS)
        if digest(data) != row["after_hash"]:
            return "uncertain"
        if row["operation"] == "rename":
            dest = boundary.path(target).stat()
            if boundary.path(row["target"], missing=True).exists() or (
                str(dest.st_dev),
                str(dest.st_ino),
            ) != (row["device"], row["inode"]):
                return "uncertain"
        return "completed"
    except (OSError, ValueError):
        return "uncertain"


def recover(db, boundary):
    for row in db.execute(
        "SELECT * FROM file_intent JOIN run ON run.id=file_intent.run WHERE status='running'"
    ).fetchall():
        outcome = reconcile(boundary, row)
        db.execute(
            "INSERT INTO run_event(run,kind,at) VALUES(?,'intent_reconciled',?)",
            (row["id"], time.time()),
        )
        db.execute(
            "UPDATE run SET status=?,error=? WHERE id=?",
            (outcome, "review_required" if outcome == "uncertain" else None, row["id"]),
        )
    db.execute(
        "UPDATE run SET status='interrupted',error='interrupted' "
        "WHERE status IN ('queued','running','awaiting_approval','cancelling')"
    )


class BusyError(Exception):
    pass


def request_fingerprint(payload):
    if not payload.get("search_query"):
        payload = {k: v for k, v in payload.items() if k not in {"evidence_mode", "search_query"}}
    return digest(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    )


def admit(
    store, cid, key, payload, limit, deadline, provider, model, *, internal=False, occupied=0
):
    fingerprint = request_fingerprint(payload)
    if internal != cid.startswith(RESERVED):
        raise KeyError("Conversation unavailable")
    if not internal:
        safe_text(payload["prompt"])
    with store.tx(True) as db:
        if internal and cid.startswith("@api:"):
            cutoff = time.time() - TEMPORARY_RETENTION
            db.execute(
                "DELETE FROM run WHERE seq IN (SELECT seq FROM run WHERE conversation GLOB '@api:*' "
                "AND finished IS NOT NULL AND created<? ORDER BY created LIMIT 64)",
                (cutoff,),
            )
            db.execute(
                "DELETE FROM run WHERE conversation=? AND client=? AND finished IS NOT NULL AND created<?",
                (cid, key, cutoff),
            )
        if internal:
            db.execute(
                "INSERT OR IGNORE INTO conversation(id,title,created) VALUES(?,'Desktop tasks',?)",
                (cid, time.time()),
            )
        required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())
        old = db.execute(
            "SELECT id,fingerprint FROM run WHERE conversation=? AND client=?", (cid, key)
        ).fetchone()
        if old:
            if old["fingerprint"] != fingerprint:
                raise ConflictError("Request identifier already used for different input")
            return old["id"], False
        if (
            occupied >= limit
            or db.execute(
                "SELECT count(*) FROM run WHERE status IN ('queued','running','cancelling','awaiting_approval')"
            ).fetchone()[0]
            >= limit
        ):
            raise BusyError()
        rid = uuid4().hex
        db.execute(
            "INSERT INTO run(id,conversation,client,status,created,fingerprint,deadline,provider,model) "
            "VALUES(?,?,?,'queued',?,?,?,?,?)",
            (rid, cid, key, time.time(), fingerprint, deadline, provider, model),
        )
        return rid, True


def existing(store, cid, key, payload):
    with store.tx() as db:
        row = db.execute(
            "SELECT id,fingerprint FROM run WHERE conversation=? AND client=?", (cid, key)
        ).fetchone()
        if row and row["fingerprint"] != request_fingerprint(payload):
            raise ConflictError("Request identifier already used for different input")
        return row["id"] if row else None


def move(store, rid, status, *, error=None, prompt=None, usage=None):
    with store.tx(True) as db:
        old = required(db.execute("SELECT status FROM run WHERE id=?", (rid,)).fetchone())["status"]
        if status not in EDGES.get(old, ()):
            return False
        db.execute(
            "UPDATE run SET status=?,error=?,usage=coalesce(?,usage) WHERE id=?",
            (status, error, json.dumps(usage) if usage is not None else None, rid),
        )
        if prompt is not None:
            store.append(db, rid, {"role": "user", "content": prompt})
        return True


def event(store, rid, kind):
    with store.tx(True) as db:
        if not db.execute(
            "INSERT INTO run_event(run,kind,at) SELECT id,?,? FROM run WHERE id=? AND status='running'",
            (kind, time.time(), rid),
        ).rowcount:
            raise ConflictError("Run no longer active")


def view(store, rid, conversation=None):
    with store.tx() as db:
        r = required(
            db.execute(
                "SELECT id,conversation,status,client,created,started,finished,deadline,error,usage,provider,model "
                "FROM run WHERE id=? AND (? IS NULL OR conversation=?)",
                (rid, conversation, conversation),
            ).fetchone()
        )
    with store.snapshot(r["conversation"]) as db:
        # Expiry, clearing memory and revoking document access also apply to replay.
        current = required(
            db.execute(
                "SELECT status,usage,error,started,finished FROM run WHERE id=?", (rid,)
            ).fetchone()
        )
        r.update(current)
        r["usage"] = json.loads(r["usage"] or "{}")
        factual_status = r["usage"].pop("answer_status", None)
        r.update(response=None, citations=[], result_state="unavailable", answer_status=None)
        if r["status"] == "completed":
            from nanobot.session.retrieval import citation_row

            refs = [row[0] for row in db.execute(
                "SELECT citation FROM source WHERE run=?1 AND citation IS NOT NULL "
                "UNION ALL SELECT citation FROM source_passage WHERE run=?1", (rid,))]
            if any(citation_row(db, ref) is None for ref in refs):
                r["result_state"] = "source_unavailable"
                return r
            for path, version in db.execute("SELECT path,version FROM source WHERE run=?", (rid,)):
                try:
                    fresh = digest(store.boundary.read(path, PROCESS)) == version
                except (OSError, ValueError):
                    fresh = False
                if not fresh:
                    r["result_state"] = "source_unavailable"
                    return r
            msg = db.execute(
                "SELECT body FROM message WHERE run=? AND role='assistant' ORDER BY id DESC LIMIT 1",
                (rid,),
            ).fetchone()
            if msg:
                r["response"] = json.loads(msg[0])["content"]
                r["result_state"] = "available"
                r["answer_status"] = factual_status
            r["citations"] = refs
        return r


def events(store, rid, after, limit):
    with store.tx() as db:
        required(db.execute("SELECT id FROM run WHERE id=?", (rid,)).fetchone())
        return [
            dict(r)
            for r in db.execute(
                "SELECT run,seq,kind,at FROM run_event WHERE run=? AND seq>? ORDER BY seq LIMIT ?",
                (rid, after, limit),
            )
        ]


def listing(store, cid, after, limit, key=None, *, latest=False, before=None):
    with store.snapshot(cid) as db:
        if key:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT seq,id,status,created FROM run WHERE conversation=? AND client=? AND seq>?",
                    (cid, key, after),
                )
            ]
        return [
            dict(r)
            for r in db.execute(
                "SELECT seq,id,status,created FROM run WHERE conversation=? AND seq>? AND seq<=? "
                + ("ORDER BY seq DESC" if latest else "ORDER BY seq") + " LIMIT ?",
                (cid, after, before - 1 if before is not None else 2**63 - 1, limit),
            )
        ]
