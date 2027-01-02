"""Conversation-authorized memory views and opt-in references inside the leased database."""

import json
import time

from nanobot.session.storage import ConflictError, required, safe_text

VISIBLE = "(conversation=?1 OR id IN (SELECT memory FROM memory_link WHERE conversation=?1))"
EXPIRED = "SELECT id,conversation FROM memory WHERE " + VISIBLE + " AND expires<=?2"


def migrate(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("ALTER TABLE memory ADD COLUMN subject TEXT")
        db.execute(
            "ALTER TABLE memory ADD COLUMN source_message INTEGER REFERENCES message(id) ON DELETE SET NULL"
        )
        db.execute("""CREATE TABLE memory_link(
            conversation TEXT NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
            memory TEXT NOT NULL REFERENCES memory(id) ON DELETE CASCADE,
            PRIMARY KEY(conversation,memory))""")
        db.execute("CREATE INDEX linked_memory ON memory_link(memory,conversation)")
        db.execute("PRAGMA user_version=6")


def public_chat(db, cid):
    if cid.startswith("@"):
        raise KeyError("Conversation unavailable")
    return required(db.execute("SELECT id FROM conversation WHERE id=?", (cid,)).fetchone())


def targets(db, mid):
    return [
        row[0] for row in db.execute("SELECT conversation FROM memory_link WHERE memory=?", (mid,))
    ]


def purge_expired(store, db, cid):
    expired = "SELECT id FROM memory WHERE " + VISIBLE + " AND expires<=?2"
    args = (cid, time.time())
    affected = db.execute(
        "SELECT conversation FROM memory WHERE id IN (" + expired + ") "
        "UNION SELECT conversation FROM memory_link WHERE memory IN (" + expired + ")",
        args,
    ).fetchall()
    if affected:
        db.execute("DELETE FROM memory WHERE id IN (" + expired + ")", args)
        for (scope,) in affected:
            store.invalidate_memory(db, scope)


def check_distinct(db, cid, body, subject, mid):
    for row in db.execute("SELECT id,body,subject FROM memory WHERE " + VISIBLE, (cid,)):
        if row["id"] == mid:
            continue
        if row["body"].strip().casefold() == body.strip().casefold():
            raise ConflictError("This memory already exists in the conversation")
        if subject and (row["subject"] or "").casefold() == subject.casefold():
            raise ConflictError(
                "This subject already has a memory. Review and edit the existing record"
            )


def link(store, cid, mid, destination, revision):
    with store.tx(True) as db:
        public_chat(db, destination)
        public_chat(db, cid)
        purge_expired(store, db, destination)
        row = required(
            db.execute("SELECT * FROM memory WHERE conversation=? AND id=?", (cid, mid)).fetchone()
        )
        if (
            cid == destination
            or not row["reviewed"]
            or row["category"] not in {"project", "fact"}
            or row["revision"] != revision
            or row["expires"] is not None
            and row["expires"] <= time.time()
        ):
            raise ConflictError(
                "Use a current reviewed fact or project note in another conversation"
            )
        if destination in targets(db, mid):
            return
        if (
            len(targets(db, mid)) >= 128
            or db.execute(
                "SELECT count(*) FROM memory WHERE " + VISIBLE, (destination,)
            ).fetchone()[0]
            >= 128
        ):
            raise ValueError("Memory sharing limit reached")
        check_distinct(db, destination, row["body"], row["subject"], mid)
        db.execute("INSERT INTO memory_link VALUES(?,?)", (destination, mid))
        db.execute("UPDATE conversation SET revision=revision+1 WHERE id=?", (destination,))


def unlink(store, cid, mid, revision):
    with store.tx(True) as db:
        public_chat(db, cid)
        if not db.execute(
            """DELETE FROM memory_link WHERE conversation=? AND memory=?
            AND EXISTS(SELECT 1 FROM memory WHERE id=? AND revision=?)""",
            (cid, mid, mid, revision),
        ).rowcount:
            raise ConflictError("Memory changed or unavailable")
        store.invalidate_memory(db, cid)


def page(store, cid, term, category, expiration, origin, order, offset, limit):
    filters = [VISIBLE]
    args = [cid]
    if term:
        # Match Unicode consistently even on SQLite builds without ICU.
        filters.append("instr(folded(body),folded(?))>0")
        args.append(term)
    if category:
        filters.append("category=?")
        args.append(category)
    if expiration:
        filters.append("expires IS " + ("NOT NULL" if expiration == "scheduled" else "NULL"))
    if origin:
        filters.append("conversation" + ("=" if origin == "owned" else "!=") + "?1")
    where = " AND ".join(filters)
    with store.snapshot(cid) as db:
        public_chat(db, cid)
        db.create_function("folded", 1, str.casefold, deterministic=True)
        column = "created" if order == "created" else "updated"
        rows = db.execute(
            "SELECT * FROM memory WHERE "
            + where
            + " ORDER BY "
            + column
            + " DESC,id LIMIT ? OFFSET ?",
            (*args, limit, offset),
        ).fetchall()
        if len(rows) < limit and (rows or offset == 0):
            total = offset + len(rows)
        else:
            total = db.execute("SELECT count(*) FROM memory WHERE " + where, args).fetchone()[0]
        return {"total": total, "items": [dict(r) for r in rows]}


def origin_message(db, cid, message):
    row = required(
        db.execute(
            """SELECT m.body FROM message m JOIN run r ON r.id=m.run
        WHERE m.id=? AND r.conversation=? AND m.role='user'""",
            (message, cid),
        ).fetchone()
    )
    safe_text(json.loads(row["body"])["content"])
