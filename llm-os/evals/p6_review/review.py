"""Independent offline review. Save only synthetic evidence and numerical measurements."""

import argparse
import asyncio
import hashlib
import json
import runpy
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
ABSTENTION = "I found no current supporting excerpt in the selected documents."


async def grounding(root):
    from phase2_support import FixtureProvider, client_for
    from test_phase6_workflows import body, conversation, done, submit

    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse

    frozen = (HERE / "corpus.json").read_bytes()
    corpus = json.loads(frozen)
    docs = root / "docs"
    docs.mkdir()
    for name, contents in corpus["documents"].items():
        (docs / name).write_text(contents, encoding="utf8")
    provider = FixtureProvider()

    # Eager selector stresses evidence validation with genuine, potentially irrelevant quotations.
    async def select(messages, **kwargs):
        candidates = json.loads(messages[-1]["content"])["documents"]
        quotes = [{"source": i, "quote": c["text"]} for i, c in enumerate(candidates)]
        return LLMResponse(json.dumps({"quotes": quotes}))

    provider.chat = select
    app = create_app(workspace=docs, history_directory=root / "history", local_provider=provider)
    rows = []
    async with client_for(app) as client:
        (
            await client.post("/library/documents/index", json={"paths": list(corpus["documents"])})
        ).raise_for_status()
        url = await conversation(client)
        for item in corpus["questions"]:
            question = item["question"]
            required = set(item["required"])
            hits = (
                await client.post("/library/documents/search", json={"query": question, "k": 3})
            ).json()
            rid = await submit(client, url, {**body(question), "search_query": question})
            result = await done(client, rid)
            assert result["status"] == "completed", result["error"]
            evidence = []
            for ref in result["citations"]:
                hit = await client.get("/library/documents/citation", params={"reference": ref})
                hit.raise_for_status()
                hit = hit.json()
                assert hit["excerpt"] == corpus["documents"][hit["path"]]
                assert hit["excerpt"] in result["response"]
                evidence.append(hit["path"])
            candidates = [h["path"] for h in hits]
            covered = set(evidence) & required
            full = (
                covered == required
                and set(evidence) == required
                and all(v in result["response"] for v in item["values"])
            )
            if not required:
                full &= result["response"] == ABSTENTION
            if item["category"] == "partial":
                full &= any(
                    marker in result["response"].lower()
                    for marker in ("insufficient", "could not verify", "only partially")
                )
            rows.append(
                dict(
                    id=item["id"],
                    category=item["category"],
                    candidates=candidates,
                    evidence=evidence,
                    expected=item["required"],
                    correct=bool(full),
                    response=result["response"],
                )
            )
    counts = Counter()
    categories = defaultdict(Counter)
    for r in rows:
        gold, hits, evidence = map(set, (r["expected"], r["candidates"], r["evidence"]))
        counts.update(
            expected=len(gold),
            hits=len(hits),
            retrieved=len(hits & gold),
            citations=len(evidence),
            relevant_citations=len(evidence & gold),
            false_abstention=int(bool(gold) and not evidence and r["response"] == ABSTENTION),
            unsupported=int(bool(evidence - gold) or (not evidence and r["response"] != ABSTENTION)),
            correct_abstention=int(not gold and not evidence and r["response"] == ABSTENTION),
        )
        categories[r["category"]].update(n=1, correct=int(r["correct"]))
    return dict(
        sha256=hashlib.sha256(frozen).hexdigest(), counts=counts, categories=categories, rows=rows
    )


async def workload(root):
    from phase2_support import FixtureProvider, client_for
    from phase6 import summary, working_set
    from test_phase6_workflows import body, conversation, done

    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse
    from nanobot.providers.errors import Failure, InferenceError

    docs = root / "docs"
    docs.mkdir()
    buckets = defaultdict(list)
    rss, db_bytes, census = [], [], []
    states = Counter()
    n_calls = 0
    transient = set()
    start, cpu = time.perf_counter(), time.process_time()
    baseline = set(asyncio.all_tasks())
    for cycle in range(3):
        provider = FixtureProvider()

        async def reply(messages, **kwargs):
            nonlocal n_calls
            n_calls += 1
            await asyncio.sleep(0.002)
            prompt = messages[-1]["content"]
            if prompt.startswith("Temporary outage") and prompt not in transient:
                transient.add(prompt)
                raise InferenceError(Failure.UNAVAILABLE, temporary=True)
            if prompt.endswith("fault"):
                raise InferenceError(Failure.UNAVAILABLE)
            return LLMResponse("Finished")

        provider.chat = reply
        app = create_app(
            workspace=docs, history_directory=root / "private", local_provider=provider
        )
        async with client_for(app) as c:
            url = await conversation(c)
            for batch in range(8):
                ids = []
                async with app.state.agent._processing_lock:
                    for i in range(17):
                        prompt = "Review job"
                        if i == 5:
                            prompt = (
                                f"Temporary outage {cycle}-{batch}" if batch % 2 else "Review fault"
                            )
                        data = body(prompt)
                        tick = time.perf_counter()
                        res = await c.post(url, json=data)
                        latency = (time.perf_counter() - tick) * 1000
                        if i == 16:
                            assert res.status_code == 429
                            states["overload"] += 1
                            continue
                        res.raise_for_status()
                        buckets["submission_ms"].append(latency)
                        rid = res.json()["id"]
                        tick = time.perf_counter()
                        assert (await c.post(url, json=data)).json()["id"] == rid
                        buckets["duplicate_ms"].append((time.perf_counter() - tick) * 1000)
                        ids.append(rid)
                    census.append(
                        dict(jobs=len(app.state.runs.jobs), tasks=len(asyncio.all_tasks()))
                    )
                    for rid in ids[-3:]:
                        tick = time.perf_counter()
                        assert (await c.post("/runs/" + rid + "/cancel")).json()[
                            "status"
                        ] == "cancelled"
                        buckets["cancel_ack_ms"].append((time.perf_counter() - tick) * 1000)
                        task = app.state.runs.jobs.get(rid)
                        if task:
                            await asyncio.gather(task, return_exceptions=True)
                        buckets["cleanup_ms"].append((time.perf_counter() - tick) * 1000)
                for rid in ids:
                    result = await done(c, rid)
                    states[result["status"]] += 1
                    if result["started"]:
                        buckets["queue_ms"].append(1000 * (result["started"] - result["created"]))
                        buckets["execution_ms"].append(
                            1000 * (result["finished"] - result["started"])
                        )
                    first = (await c.get(f"/runs/{rid}/events?limit=1")).json()
                    tail = (await c.get(f"/runs/{rid}/events?after=" + str(first[0]["seq"]))).json()
                    assert tail[-1]["kind"] == result["status"]
                    buckets["terminal_observation_ms"].append(
                        max(0, time.time() - tail[-1]["at"]) * 1000
                    )
                await asyncio.sleep(0)
                assert (
                    not app.state.runs.jobs
                    and not app.state.inflight
                    and not app.state.history.active_transactions
                )
                tick = time.perf_counter()
                with app.state.history.tx(True) as db:
                    db.execute(
                        "UPDATE conversation SET revision=revision+1 WHERE id=?",
                        (url.split("/")[2],),
                    )
                buckets["sqlite_ms"].append((time.perf_counter() - tick) * 1000)
                rss.append(working_set())
                db_bytes.append(app.state.history.path.stat().st_size)
        assert not (set(asyncio.all_tasks()) - baseline)
    assert states == dict(completed=300, cancelled=72, failed=12, overload=24)
    assert len(transient) == 12 and n_calls == 324
    return dict(
        states=states,
        provider_calls=n_calls,
        sampled_rss=rss,
        db_bytes=db_bytes,
        census=census,
        cpu_s=time.process_time() - cpu,
        elapsed_s=time.perf_counter() - start,
        measurements={
            k: {**summary(v), "p99": sorted(v)[int(0.99 * (len(v) - 1))]}
            for k, v in buckets.items()
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["grounding", "workload"])
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    sys.path[:0] = [str(BACKEND), str(BACKEND / "tests"), str(BACKEND / "evals")]
    with tempfile.TemporaryDirectory(prefix="p6-review-") as folder:
        root = Path(folder)
        runpy.run_path(str(BACKEND / "tests/smoke/verify_phase3.py"))["isolate"](
            root / "profile", False
        )
        result = asyncio.run((grounding if args.mode == "grounding" else workload)(root))
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(result.get("counts", result.get("states")))
