"""Explicit local legacy import. The source is never modified."""

import argparse
import hashlib
import json
import os
import stat
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from nanobot.permissions.workspace import Workspace, check_name, checked_stat
from nanobot.session.storage import ConflictError, History, safe_text, transcript


def source_bytes(path):
    for parent in reversed(path.parents):
        checked_stat(parent)
    st = checked_stat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 2_000_000:
        raise ValueError("Unsupported legacy file")
    with path.open("rb") as f:
        if not os.path.samestat(st, os.fstat(f.fileno())):
            raise PermissionError("Legacy source changed")
        data = f.read(2_000_001)
        if (
            not os.path.samestat(st, checked_stat(path))
            or len(data) != st.st_size
            or os.fstat(f.fileno()).st_mtime_ns != st.st_mtime_ns
        ):
            raise ValueError("Legacy source changed")
    return data


def import_file(store, root, relative):
    root = Path(root).absolute()
    name = Path(relative)
    if not (
        len(name.parts) == 2
        and name.parts[0] == "sessions"
        and name.suffix == ".jsonl"
        or name.as_posix() in {"memory/MEMORY.md", "memory/HISTORY.md"}
    ):
        raise ValueError("Select a legacy session or memory file")
    check_name(name.name)
    key = name.as_posix()
    data = source_bytes(root / name)
    digest = hashlib.sha256(data).hexdigest()
    rejected, unknown, messages, meta, seen = [], [], [], {}, set()
    markdown = name.suffix == ".md"
    if not markdown:
        for n, line in enumerate(data.splitlines(), 1):
            if n > 10000:
                raise ValueError("Legacy file exceeds record limit")
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError()
                if row.get("_type") == "metadata":
                    for field in ("key", "created_at", "updated_at", "last_consolidated"):
                        if field in row:
                            meta[field] = safe_text(str(row[field]), 200)
                    if row.keys() - {"_type", *meta}:
                        unknown.append(n)
                    continue
                if row.get("role") not in {"assistant", "user", "tool"}:
                    raise ValueError()
                proposal = row["role"] == "assistant" and bool(row.get("tool_calls"))
                content = row.get("content")
                content = "" if proposal and content in (None, "") else safe_text(content, 16000)
                msg = {"role": row["role"], "content": content}
                if proposal:
                    # Preserve the safe projection used by native saved turns; the source
                    # file retains unmapped tool metadata and non-path arguments.
                    sanitized = transcript({**msg, "tool_calls": row["tool_calls"]})
                    msg["tool_calls"] = sanitized["tool_calls"]
                    if msg["tool_calls"] != row["tool_calls"]:
                        unknown.append(n)
                for field in ("name", "tool_call_id"):
                    if field in row:
                        msg[field] = safe_text(row[field], 256)
                ident = row.get("id")
                if ident is not None:
                    ident = safe_text(str(ident), 128)
                    if ident in seen:
                        rejected.append(n)
                        continue
                    seen.add(ident)
                    msg["legacy_id"] = ident
                extra = row.keys() - {"role", "content", "id", "timestamp", "name", "tool_call_id"}
                if proposal:
                    extra.discard("tool_calls")
                if "timestamp" in row:
                    try:
                        msg["timestamp"] = datetime.fromisoformat(row["timestamp"]).isoformat()
                    except (ValueError, TypeError):
                        extra.add("timestamp")
                if extra:
                    unknown.append(n)
                messages.append(msg)
            except (ValueError, TypeError, KeyError, AttributeError):
                rejected.append(n)
    report = {
        "importer_version": 1,
        "imported": 0,
        "skipped": False,
        "rejected_lines": rejected,
        "unmapped_fields_at": sorted(set(unknown)),
    }
    with store.tx(True) as db:
        prior = db.execute(
            "SELECT digest,conversation FROM import_source WHERE name=?", (key,)
        ).fetchone()
        if prior:
            if prior["digest"] != digest:
                raise ConflictError("Previously imported source changed")
            return dict(report, skipped=True, conversation=prior["conversation"])
        identity = meta.get("key")
        if (
            identity
            and db.execute("SELECT 1 FROM import_source WHERE legacy_key=?", (identity,)).fetchone()
        ):
            raise ConflictError("Legacy conversation identity already imported")
        cid = store.new(db, "Imported " + name.stem[:90])
        if markdown and data.strip():
            body = safe_text(data.decode("utf-8-sig"), 16000)
            now = time.time()
            db.execute(
                "INSERT INTO memory(id,conversation,category,body,provenance,reviewed,created,updated) VALUES(?,?,'legacy',?,?,0,?,?)",
                (uuid4().hex, cid, body, key, now, now),
            )
            report["imported"] = 1
        if messages:
            rid = uuid4().hex
            db.execute(
                "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'imported',?)",
                (rid, cid, time.time()),
            )
            for msg in messages:
                store.append(db, rid, msg)
            report["imported"] = len(messages)
        db.execute(
            "INSERT INTO import_source VALUES(?,?,?,?,?)",
            (key, digest, identity, json.dumps(meta), cid),
        )
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Import integrity check failed")
    return dict(report, conversation=cid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("workspace", "data-dir", "legacy-root", "file"):
        parser.add_argument("--" + option, required=True)
    a = parser.parse_args()
    store = History(Workspace(a.workspace), a.data_dir)
    try:
        print(json.dumps(import_file(store, a.legacy_root, a.file)))
    finally:
        store.close()


if __name__ == "__main__":
    main()
