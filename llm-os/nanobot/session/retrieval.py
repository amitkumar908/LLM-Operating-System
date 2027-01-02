"""Explicit selection, incremental lexical indexing and version-checked excerpts."""

import hashlib
import math
import re
import unicodedata
from collections import Counter
from pathlib import PurePosixPath

from nanobot.permissions.workspace import PROCESS
from nanobot.session.storage import SECRET, History, path_key

MAX_DOCS = 128
MAX_CHUNKS = 256
# Function words do not distinguish passages in natural-language queries.
STOPWORDS = frozenset(
    "a an the in on for of with and or is are was were do does did "
    "what which who where when how can could would should to it its "
    "this that from at by both give find me my mein ka ki ke hai kya".split()
)


def words(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in normalized)
    return normalized.split()


def chunks(text, lines, overlap):
    source = text.splitlines()
    start = 0
    while start < len(source):
        end = min(start + lines, len(source))
        value = "\n".join(source[start:end])
        length = len(value)
        if length > 3000:
            while length > 3000:
                end -= 1
                if end == start:
                    raise ValueError("A line exceeds the chunk limit")
                length -= len(source[end]) + 1
            value = "\n".join(source[start:end])
        if value.strip():
            yield start + 1, end, value
        if end == len(source):
            break
        start = max(start + 1, end - overlap)


def ensure_fts(db):
    if not db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
        return False
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='terms'").fetchone():
        db.execute(
            "CREATE VIRTUAL TABLE terms USING fts5(text, content='chunk', content_rowid='id')"
        )
        db.execute(
            "CREATE TRIGGER terms_add AFTER INSERT ON chunk BEGIN INSERT INTO terms(rowid,text) VALUES(new.id,new.text); END"
        )
        db.execute(
            "CREATE TRIGGER terms_del AFTER DELETE ON chunk BEGIN INSERT INTO terms(terms,rowid,text) VALUES('delete',old.id,old.text); END"
        )
        db.execute("INSERT INTO terms(terms) VALUES('rebuild')")
    return True


def relative(value):
    path = PurePosixPath(value.replace("\\", "/"))
    if (
        path.is_absolute()
        or ".." in path.parts
        or ":" in value
        or path.suffix.lower() not in {".md", ".txt"}
    ):
        raise ValueError("Select a relative TXT or Markdown file")
    if SECRET.search(value):
        raise ValueError("Invalid source name")
    return str(path)


def forget_document(db, path):
    path = path_key(path)
    # A saved retrieval may contain a cached excerpt or derivative assistant answer.
    for row in db.execute(
        "SELECT DISTINCT conversation FROM run JOIN source ON run.id=source.run WHERE path_key=?",
        (path,),
    ).fetchall():
        History.invalidate_memory(db, row[0])
    db.execute(
        "DELETE FROM message WHERE role!='user' AND run IN (SELECT run FROM source WHERE path_key=?)",
        (path,),
    )
    db.execute(
        "UPDATE run SET memory_context=2 WHERE id IN (SELECT run FROM source WHERE path_key=?)",
        (path,),
    )
    db.execute("DELETE FROM source WHERE run IN (SELECT run FROM source WHERE path_key=?)", (path,))
    db.execute("DELETE FROM document WHERE path_key=?", (path,))


def refresh(store, paths, *, rebuild=False, lines=8, overlap=1):
    if not 1 <= lines <= 40 or not 0 <= overlap < lines or len(paths) > 32:
        raise ValueError("Index selection or chunk options exceed limits")
    names = {path_key(relative(p)): relative(p) for p in paths}
    changed = 0
    indexed_paths = []
    with store.tx(True) as db:
        fts = ensure_fts(db)
        if rebuild:
            for row in db.execute("SELECT path FROM document").fetchall():
                if path_key(row[0]) not in names:
                    forget_document(db, row[0])
        for key, name in sorted(names.items()):
            try:
                data = store.boundary.read(name, PROCESS)
            except (FileNotFoundError, PermissionError):
                forget_document(db, name)
                continue
            text = data.decode("utf-8-sig")
            if "\x00" in text or SECRET.search(text):
                forget_document(db, name)
                continue
            version = hashlib.sha256(data).hexdigest()
            did = hashlib.sha256(f"{store.path.stem}/{key}".encode()).hexdigest()
            prior = db.execute(
                "SELECT version,lines,overlap FROM document WHERE id=?", (did,)
            ).fetchone()
            indexed_paths.append(name)
            if prior and tuple(prior) == (version, lines, overlap) and not rebuild:
                continue
            pieces = list(chunks(text, lines, overlap))
            if len(pieces) > MAX_CHUNKS:
                raise ValueError("Document exceeds the index chunk limit")
            db.execute(
                "INSERT INTO document VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET version=excluded.version,path=excluded.path, "
                "lines=excluded.lines,overlap=excluded.overlap",
                (did, name, version, lines, overlap, key),
            )
            db.execute("DELETE FROM chunk WHERE document=?", (did,))
            db.executemany(
                "INSERT INTO chunk(document,start_line,end_line,text) VALUES(?,?,?,?)",
                ((did, *p) for p in pieces),
            )
            changed += 1
        count = db.execute("SELECT count(*) FROM document").fetchone()[0]
        if count > MAX_DOCS:
            raise ValueError("Workspace index exceeds document limit")
    return {
        "documents": count,
        "changed": changed,
        "indexed_paths": indexed_paths,
        "engine": "fts5-bm25" if fts else "bounded-lexical",
    }


def index_page(store, offset, limit, selected=None):
    store.boundary.path("")
    with store.tx() as db:
        count = db.execute("SELECT count(*) FROM document").fetchone()[0]
        if selected is not None:
            rows = db.execute("SELECT path,version FROM document WHERE path_key=?",
                              (path_key(relative(selected)),)).fetchall()
        else:
            rows = db.execute("SELECT path,version FROM document ORDER BY path_key LIMIT ? OFFSET ?",
                              (limit, offset)).fetchall()
    items = []
    for path, version in rows:
        try:
            data = store.boundary.read(path, PROCESS)
            status = "indexed" if hashlib.sha256(data).hexdigest() == version else "outdated"
        except (OSError, ValueError):
            status = "unavailable"
        items.append({"path": path, "status": status})
    return {"documents": count, "items": items}


def overview(store, document):
    with store.tx() as db:
        rows = db.execute(
            "SELECT c.id,c.document,c.start_line,c.end_line,d.path,d.version FROM chunk c "
            "JOIN document d ON c.document=d.id WHERE d.path_key=? ORDER BY c.start_line LIMIT ?",
            (path_key(relative(document)), MAX_CHUNKS),
        ).fetchall()
        if not rows:
            return []
        picks = sorted({0, len(rows) // 2, len(rows) - 1})
        return [hit for i in picks if (hit := validate(store, dict(rows[i])))]


def remove(store, path):
    with store.tx(True) as db:
        forget_document(db, relative(path))


def search(store, query, k=4, *, grounded=False, document=None):
    terms = list(dict.fromkeys(term for term in words(query) if term not in STOPWORDS))[:16]
    if not 1 <= k <= 10 or len(query) > 512:
        raise ValueError("Query exceeds search limits")
    if grounded:
        from nanobot.session.grounding import interpret, passage_score

        needs = interpret(query)
        # Add subject forms to the existing lexical shortlist. FTS still bounds the reranker.
        terms = list(dict.fromkeys([*terms, *(t for need in needs for t in sorted(need.anchors))]))[:24]
    if not terms:
        return []
    with store.tx() as db:
        fields = "c.id,c.start_line,c.end_line,c.text,d.id AS document,d.path,d.version"
        selection = (path_key(relative(document)),) if document else ()
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='terms'").fetchone():
            scope = " AND d.path_key=?" if selection else ""
            sql = f"SELECT {fields}, -bm25(terms) AS score FROM terms JOIN chunk c ON c.id=terms.rowid JOIN document d ON d.id=c.document WHERE terms MATCH ?{scope} ORDER BY bm25(terms),d.path,c.start_line LIMIT ?"
            rows = [
                dict(r)
                for r in db.execute(sql, (" OR ".join('"' + t + '"' for t in terms), *selection, k * 16))
            ]
        else:
            rows = []
            scope = " WHERE d.path_key=?" if selection else ""
            for r in db.execute(f"SELECT {fields} FROM chunk c JOIN document d ON d.id=c.document{scope}", selection):
                freq = Counter(words(r["text"]))
                score = sum(math.log1p(freq[t]) for t in terms)
                if score:
                    row = dict(r)
                    # Keep the chunk text until query-term coverage has been compared.
                    rows.append(dict(row, score=score))
            rows.sort(key=lambda r: (-r["score"], r["path"], r["start_line"]))
            rows = rows[: k * 16]
        # Compare term coverage only within the bounded lexical shortlist. A passage
        # matching every discriminating term outranks a partial match. Keep near ties
        # for longer queries so a second relevant source can use different wording.
        query_words = set(terms)
        for row in rows:
            passage = row.pop("text")
            row["coverage"] = len(query_words.intersection(words(passage)))
            row["facts"] = passage_score(needs, passage) if grounded else 0
        rows.sort(key=lambda row: (-row["facts"], -row["coverage"], -row["score"], row["path"], row["start_line"]))
        cutoff = None
        hits, seen, versions = [], set(), set()
        for row in rows:
            coverage = row.pop("coverage")
            row.pop("facts")
            if not grounded and cutoff is not None and coverage < cutoff:
                break
            if not grounded and row["document"] in seen:
                continue
            seen.add(row["document"])
            evidence = validate(store, row)
            identity = (row["version"], row["start_line"], row["end_line"]) if grounded else row["version"]
            if evidence and identity not in versions:
                if cutoff is None:
                    # Missing, stale or revoked rows cannot set the relevance threshold.
                    cutoff = coverage - (1 if coverage >= 3 else 0)
                versions.add(identity)
                hits.append(evidence)
            if len(hits) == k:
                break
    return hits


def validate(store, row):
    try:
        data = store.boundary.read(row["path"], PROCESS)
        if hashlib.sha256(data).hexdigest() != row["version"]:
            return None
        lines = data.decode("utf-8-sig").splitlines()
    except (OSError, ValueError):
        return None
    start, end = row["start_line"], row["end_line"]
    if not 1 <= start <= end <= len(lines):
        return None
    return {
        **row,
        "excerpt": "\n".join(lines[start - 1 : end]),
        "kind": "retrieved",
        "citation": f"{row['document']}:{row['version']}:{start}-{end}",
    }


def citation_row(db, citation):
    match = re.fullmatch(r"([0-9a-f]{64}):([0-9a-f]{64}):(\d{1,7})-(\d{1,7})", citation)
    if not match:
        raise KeyError("Unknown citation")
    doc, version, start, end = match.groups()
    return db.execute(
        "SELECT c.id,c.document,c.start_line,c.end_line,d.path,d.version FROM chunk c JOIN document d ON c.document=d.id "
        "WHERE d.id=? AND d.version=? AND c.start_line=? AND c.end_line=?",
        (doc, version, int(start), int(end)),
    ).fetchone()


def lookup(store, citation):
    with store.tx() as db:
        row = citation_row(db, citation)
        if row and (hit := validate(store, dict(row))):
            return hit
    raise KeyError("Source version unavailable")
