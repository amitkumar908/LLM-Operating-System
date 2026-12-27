"""Paired offline grounding evaluation with source-bound claims and stage measurements."""

import argparse
import asyncio
import hashlib
import json
import runpy
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
ABSENT = "I found no current supporting excerpt in the selected documents."


def expectations(q, docs):
    if "claims" in q:
        return q["status"], q["claims"]
    status = {"missing": "insufficient", "conflict": "conflicting", "partial": "partial"}.get(
        q["category"], "supported"
    )
    if not q["required"] and q["category"] == "exploratory":
        status = "ambiguous"
    claims = [{"source": p, "value": v} for p in q["required"] for v in q["values"] if v in docs[p]]
    return status, claims


def summary(values):
    data = sorted(values)
    return {
        key: round(data[int((len(data) - 1) * p)], 3) if data else None
        for key, p in (("p50", 0.5), ("p95", 0.95), ("max", 1))
    } | {"n": len(data)}


async def measure(root, corpus, lexical_only):
    from phase2_support import FixtureProvider, client_for
    from phase6 import working_set
    from test_phase6_workflows import body, conversation, done, submit

    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse
    from nanobot.session import continuity, retrieval

    docs = corpus["documents"]
    directory = root / "docs"
    directory.mkdir()
    for name, contents in docs.items():
        (directory / name).write_text(contents, encoding="utf8")
    provider = FixtureProvider()
    timings = {"retrieval_ms": [], "context_ms": []}
    retrieved = []
    supplied = []

    def timed(fn, key):
        def call(*args, **kwargs):
            tick = time.perf_counter()
            if lexical_only and key == "retrieval_ms":
                kwargs.pop("grounded", None)
            result = fn(*args, **kwargs)
            timings[key].append(1000 * (time.perf_counter() - tick))
            if key == "retrieval_ms":
                retrieved.extend(result)
            return result

        return call

    async def select(messages, **kwargs):
        passages = json.loads(messages[-1]["content"])["documents"]
        supplied.extend(d["text"] for d in passages)
        return LLMResponse(
            json.dumps(
                {"quotes": [{"source": i, "quote": d["text"]} for i, d in enumerate(passages)]}
            )
        )

    provider.chat = select
    app = create_app(
        workspace=directory, history_directory=root / "private", local_provider=provider
    )
    rows = []
    memory = [working_set()]
    async with client_for(app) as c:
        (await c.post("/library/documents/index", json={"paths": list(docs)})).raise_for_status()
        with (
            patch.object(retrieval, "search", timed(retrieval.search, "retrieval_ms")),
            patch.object(continuity, "context", timed(continuity.context, "context_ms")),
        ):
            url = await conversation(c)
            for q in corpus["questions"]:
                retrieved.clear()
                supplied.clear()
                status, claims = expectations(q, docs)
                rid = await submit(c, url, {**body(q["question"]), "search_query": q["question"]})
                run = await done(c, rid)
                answer = run.get("response") or ""
                refs = run["citations"]
                sources = []
                checks = []
                for ref in refs:
                    res = await c.get("/library/documents/citation", params={"reference": ref})
                    if not res.is_success:
                        continue
                    hit = res.json()
                    actual = docs[hit["path"]].splitlines()[hit["start_line"] - 1 : hit["end_line"]]
                    if hit["excerpt"] != "\n".join(actual):
                        continue
                    sources.append(hit["path"])
                    # A value must be displayed inside the block attributed to this source.
                    marker = hit["path"] + f" (lines {hit['start_line']}–{hit['end_line']})\n"
                    block = answer.partition(marker)[2].split("\n\n")[0]
                    checks.extend(
                        (cl["source"], cl["value"])
                        for cl in claims
                        if cl["source"] == hit["path"]
                        and cl["value"] in hit["excerpt"]
                        and cl["value"] in block
                    )
                predicted = run.get("answer_status") or (
                    "insufficient"
                    if answer == ABSENT
                    else "partial"
                    if "only partially" in answer
                    else "supported"
                )
                gold = {cl["source"] for cl in claims}
                labels = {(cl["source"], cl["value"]) for cl in claims}
                valid_result = run["status"] == "completed"
                missing_ok = all(w in answer.lower() for w in q.get("missing", []))
                correct = (
                    valid_result
                    and predicted == status
                    and set(checks) == labels
                    and set(sources) == gold
                    and len(sources) == len(refs)
                    and missing_ok
                    and (bool(claims) or (not refs and (answer == ABSENT or "?" in answer)))
                )
                rows.append(
                    dict(
                        id=q["id"],
                        category=q["category"],
                        expected=status,
                        predicted=predicted,
                        correct=correct,
                        terminal=run["status"],
                        sources=sources,
                        required=sorted(gold),
                        claims=claims,
                        verified=sorted(set(checks)),
                        candidates=[h["path"] for h in retrieved],
                        passages=[h["excerpt"] for h in retrieved],
                        supplied=len(supplied),
                        answer=answer,
                        refs=len(refs),
                        valid=len(sources),
                        calls=run["usage"].get("calls", 0),
                    )
                )
                memory.append(working_set())
    metrics = Counter()
    categories = {}
    for row in rows:
        g = set(row["required"])
        hits = row["candidates"]
        sources = row["sources"]
        s = row["expected"]
        metrics.update(
            total=1,
            correct=int(row["correct"]),
            positive=int(bool(g)),
            false_abstain=int(
                bool(g) and not sources and row["predicted"] in ("ambiguous", "insufficient")
            ),
            unsupported=int(
                any(p not in g for p in sources)
                or (not sources and row["predicted"] not in ("ambiguous", "insufficient"))
            ),
            relevant=sum(p in g for p in sources),
            valid=row["valid"],
            refs=row["refs"],
            gold_docs=len(g),
            retrieved_docs=len(g.intersection(hits)),
            hits=len(hits),
            relevant_hits=sum(
                any(cl["source"] == p and cl["value"] in excerpt for cl in row["claims"])
                for p, excerpt in zip(hits, row["passages"], strict=True)
            ),
        )
        c = categories.setdefault(s, [0, 0])
        c[0] += row["correct"]
        c[1] += 1
    return dict(
        metrics=metrics,
        categories=categories,
        timing={k: summary(v) for k, v in timings.items()},
        rss_mib=[round(v / 2**20, 2) for v in (memory[0], max(memory), memory[-1])],
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["regression", "confirmation"])
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--lexical-only",
        action="store_true",
        help="Use the historical lexical shortlist with the current evidence assessor",
    )
    args = parser.parse_args()
    if args.lexical_only and args.split != "regression":
        parser.error("The ablation uses the regression set")
    path = (
        HERE / "confirmation.json"
        if args.split == "confirmation"
        else HERE.parent / "p6_review/corpus.json"
    )
    raw = path.read_bytes()
    corpus = json.loads(raw)
    questions = corpus["questions"]
    assert (
        len({q["id"] for q in questions})
        == len(questions)
        == (44 if args.split == "confirmation" else 60)
    )
    sys.path[:0] = [str(BACKEND), str(BACKEND / "tests"), str(BACKEND / "evals")]
    with tempfile.TemporaryDirectory(prefix="p61-offline-") as t:
        root = Path(t)
        runpy.run_path(str(BACKEND / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", False
        )
        result = asyncio.run(measure(root, corpus, args.lexical_only))
    result["corpus_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(result["metrics"], result["categories"], result["timing"], result["rss_mib"])
