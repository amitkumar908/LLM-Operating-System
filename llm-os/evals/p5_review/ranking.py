"""Score the installed checkout against immutable local document and line judgments."""

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from nanobot.permissions.workspace import Workspace  # noqa: E402
from nanobot.session import retrieval  # noqa: E402
from nanobot.session.storage import History  # noqa: E402

HASHES = {
    "documents": "faacdd891663a21ca9f512668aaa7bdac29154fe1eedea8dc6a104f4cb846118",
    "development": "b881b39e6231687177ffdd58dec86a423f851e50675e020fa72b8c6c22dd8789",
    "confirmation": "5883d46645e95f8375a57f655ee3ecabf7aec65321feccdabde8b9d4e2894592",
}


def manifest(name):
    raw = (HERE / (name + ".json")).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError("Frozen fixture changed")
    return json.loads(raw)


def original_fts_search(store, query, k):
    """Frozen v1 native ranking for reproducing the pre-review comparison."""
    terms = list(dict.fromkeys(retrieval.words(query)))[:16]
    if not terms:
        return []
    with store.tx() as db:
        rows = db.execute(
            "SELECT c.id,c.start_line,c.end_line,d.id AS document,d.path,d.version "
            "FROM terms JOIN chunk c ON c.id=terms.rowid JOIN document d ON d.id=c.document "
            "WHERE terms MATCH ? ORDER BY bm25(terms),d.path,c.start_line LIMIT ?",
            (" OR ".join('"' + word + '"' for word in terms), 16 * k),
        )
        hits = []
        seen = set()
        versions = set()
        for row in rows:
            if row["document"] in seen:
                continue
            seen.add(row["document"])
            item = retrieval.validate(store, dict(row))
            if item and item["version"] not in versions:
                hits.append(item)
                versions.add(item["version"])
            if len(hits) == k:
                break
    return hits


def score(store, documents, queries, k, search):
    total = found = returned = valid = passages = covered = empty = unanswerable = 0
    reciprocal = ndcg = macro_recall = 0.0
    rows = []
    for row in queries:
        labels = row["relevant"]
        hits = search(store, row["query"], k)
        names = [h["path"] for h in hits]
        assert len(names) == len(set(names)) and len(hits) <= k
        ranks = [i for i, name in enumerate(names, 1) if name in labels]
        supporting = verified = 0
        for hit in hits:
            path = hit["path"]
            text = documents[path]
            lines = text.splitlines()
            start, end = hit["start_line"], hit["end_line"]
            src = retrieval.lookup(store, hit["citation"])
            verified += bool(
                src["path"] == path
                and src["excerpt"] == hit["excerpt"]
                and 1 <= start <= end <= len(lines)
                and "\n".join(lines[start - 1 : end]) == hit["excerpt"]
                and hashlib.sha256(text.encode()).hexdigest() == hit["version"]
            )
            supporting += bool(path in labels and start <= labels[path] <= end)
        if labels:
            ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(labels)) + 1))
            ndcg += sum(1 / math.log2(i + 1) for i in ranks) / ideal
            macro_recall += len(ranks) / len(labels)
            reciprocal += 1 / ranks[0] if ranks else 0
            covered += bool(supporting)
        else:
            unanswerable += 1
            empty += not hits
        total += len(labels)
        found += len(ranks)
        returned += len(hits)
        valid += verified
        passages += supporting
        rows.append([row["id"], [[h["path"], h["start_line"], h["end_line"]] for h in hits]])
    answerable = len(queries) - unanswerable
    return {
        "document_precision": [found, k * len(queries)],
        "micro_document_recall": [found, total],
        "macro_document_recall": [macro_recall, answerable],
        "mrr": [reciprocal, answerable],
        "ndcg": [ndcg, answerable],
        "valid_citations": [valid, returned],
        "passage_precision": [passages, returned],
        "document_precision_returned": [found, returned],
        "evidence_coverage": [covered, answerable],
        "correct_empty": [empty, unanswerable],
        "false_positive_queries": [unanswerable - empty, unanswerable],
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["development", "confirmation"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--original-fts", action="store_true", help="Replay the pre-review FTS5 ranking"
    )
    args = parser.parse_args()
    docs, queries = manifest("documents"), manifest(args.split)
    with tempfile.TemporaryDirectory(prefix="p5-ranking-") as folder:
        root = Path(folder)
        workspace = root / "synthetic"
        for name, body in docs.items():
            path = workspace / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body.encode())
        store = History(Workspace(workspace), root / "private")
        try:
            names = list(docs)
            for begin in range(0, len(names), 32):
                engine = retrieval.refresh(store, names[begin : begin + 32])["engine"]
            if args.original_fts and engine != "fts5-bm25":
                raise ValueError("Original native replay requires SQLite FTS5")
            search = original_fts_search if args.original_fts else retrieval.search
            report = {
                "split": args.split,
                "hashes": HASHES,
                "engine": engine,
                "documents": len(names),
                "queries": len(queries),
                "at": {str(k): score(store, docs, queries, k, search) for k in (1, 3, 5)},
            }
        finally:
            store.close()
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
