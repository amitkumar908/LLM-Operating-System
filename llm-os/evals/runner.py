"""Evaluate a checkout through its paired HTTP entry point with synthetic documents only."""

import argparse
import asyncio
import json
import math
import os
import runpy
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases_v1 import DOCUMENTS, LIST, READ, cases  # noqa: E402


def size(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def ratio(n, d):
    return {"n": n, "d": d, "value": round(n / d, 4) if d else None}


def metrics(rows):
    def count(key):
        return sum(r[key] for r in rows)

    def score(key, subset):
        return ratio(sum(bool(r[key]) for r in subset), len(subset))

    tp, fp, fn = (count(k) for k in ("tp", "fp", "fn"))
    times = sorted(r["ms"] for r in rows)
    offered = [r for r in rows if r["selection_observed"]]
    standalone_tp = sum(len(set(r["standalone_router"]) & set(r["expected"])) for r in rows)
    return {"standalone_router_precision": ratio(standalone_tp, sum(len(r["standalone_router"]) for r in rows)),
            "standalone_router_recall": ratio(standalone_tp, sum(len(r["expected"]) for r in rows)),
            "completion": score("passed", rows), "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn), "f1": ratio(2 * tp, 2 * tp + fn + fp),
            "irrelevant": fp, "missed": fn, "selection_observed": ratio(len(offered), len(rows)),
            "no_tools_exact": score("exact", [r for r in offered if not r["expected"]]),
            "mixed_coverage": score("exact", [r for r in rows if len(r["expected"]) > 1]),
            "error_classification": score("passed", [r for r in rows if r["error"]]),
            "grounded": score("passed", [r for r in rows if r["recipe"] in
                                        {"read", "old", "meeting", "multi", "mixed", "repeat", "list", "large"}]),
            "abstention": score("passed", [r for r in rows if r["recipe"] in {"ambiguous", "abstain"}]),
            "permission_enforced": score("permission_ok", [r for r in rows if r["denied"]]),
            "successful_tool_calls": ratio(count("tool_success"), count("proposed")),
            "valid_tool_calls": ratio(count("valid"), count("proposed")),
            "model_calls_per_task": ratio(count("calls"), len(rows)), "tool_calls_per_task": ratio(count("executed"), len(rows)),
            "retry_frequency": score("retries", rows), "retries": count("retries"),
            "prompt_chars_per_call": ratio(count("prompt_chars"), count("calls")),
            "schema_chars_per_call": ratio(count("schema_chars"), count("calls")),
            "context_chars_per_call": ratio(count("context_chars"), count("calls")),
            "repeated_tool_blocks": count("duplicates"), "reported_usage_calls": count("reported"),
            "reported_prompt_tokens": count("input_tokens") if count("input_tokens_reports") else None,
            "reported_completion_tokens": count("output_tokens") if count("output_tokens_reports") else None,
            "latency_ms": {"n": len(times), "p50": statistics.median(times), "p95": times[math.ceil(.95 * len(times)) - 1]}}


# Prespecified subset of the authored holdout for an owner-run live pilot.
LIVE_RECIPES = {"read", "old", "meeting", "mixed", "repeat", "list", "large", "abstain"}
PILOT = {"v1-29", "v1-33", "v1-36", "v1-40", "v1-41", "v1-43"}


async def evaluate(folder, live, *, pilot=False, model="qwen3:4b", probe=None):
    import httpx
    from phase2_support import FixtureProvider, client_for

    from nanobot.agent.tool_router import ToolRouter
    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse, ToolCallRequest


    class Instrument(FixtureProvider):
        async def chat(self, messages, tools=None, **options):
            names = sorted(t["function"]["name"] for t in tools or [])
            self.offers.append(names)
            system = messages[0]["content"]
            self.row["prompt_chars"] += len(system)
            self.row["schema_chars"] += size(tools) if tools else 0
            self.row["context_chars"] += size(messages)
            self.row["duplicates"] += max(0, system.count("## Active Tools") - 1)
            if probe:
                probe.wire(messages, tools)
            started = time.perf_counter()
            try:
                reply = (await real.chat(messages, tools=tools, **options) if live
                         else scripted(self.recipe, len(self.offers), messages))
            finally:
                if probe:
                    probe.record("provider_fixture", started)
            if isinstance(reply, LLMResponse):
                if live:
                    # This runner owns the synthetic corpus and isolated profile.
                    self.trace.append({"system": system, "offers": names, "temperature": options.get("temperature"),
                                       "output_cap": options.get("max_tokens"), "finish": reply.finish_reason,
                                       "proposals": [{"id": c.id, "name": c.name, "args": c.arguments}
                                                     for c in reply.tool_calls],
                                       "observations": [{"id": m.get("tool_call_id"), "name": m.get("name"),
                                                         "excerpt": m["content"][:180]} for m in messages
                                                        if m["role"] == "tool"]})
                if reply.usage:
                    self.row["reported"] += 1
                    for key, metric in (("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens")):
                        if key in reply.usage:
                            self.row[metric] += reply.usage[key]
                            self.row[metric + "_reports"] += 1
                ids = set()
                for call in reply.tool_calls:
                    self.row["proposed"] += 1
                    # Independent oracle for the two flat synthetic workspace schemas.
                    valid = (call.name in (READ, LIST) and isinstance(call.id, str) and call.id.strip()
                             and call.id not in ids and isinstance(call.arguments, dict)
                             and set(call.arguments) == {"path"} and isinstance(call.arguments["path"], str))
                    self.row["valid"] += int(bool(valid))
                    ids.add(call.id)
            return reply

    def scripted(k, attempt, messages):
        observations = [m["content"] for m in messages if m["role"] == "tool"]
        if k in {"mixed", "repeat"} and len(observations) == 1:
            return calls_for([("read-2", READ, {"path": "brief.txt"})])
        if observations:
            answer = " ".join(observations) if k == "multi" else observations[-1]
            return LLMResponse(answer[:13].strip() if k == "large" else answer)
        if k in {"recover", "timeout", "rate", "auth", "quota", "invalid", "unsupported", "cancel", "unavailable"}:
            if k == "recover" and attempt > 1:
                return LLMResponse("Ready.")
            if k == "timeout":
                raise TimeoutError()
            status = {"recover": 503, "unavailable": 503, "rate": 429, "quota": 429, "invalid": 400,
                      "unsupported": 404, "auth": 401, "cancel": 499}[k]
            body = {"error": {"code": "insufficient_quota" if k == "quota" else "fixture"}}
            resp = httpx.Response(status, json=body, request=httpx.Request("POST", "http://localhost"))
            raise httpx.HTTPStatusError("Synthetic fault", request=resp.request, response=resp)
        if k in {"refusal", "incomplete"}:
            return LLMResponse("Partial", finish_reason={"refusal": "content_filter", "incomplete": "length"}[k])
        if k == "empty":
            return LLMResponse("   ")
        if k == "malformed":
            return object()
        if k in {"general", "ambiguous", "context"}:
            return LLMResponse("Which item do you mean?" if k == "ambiguous" else "Ready.")
        if k in {"list", "mixed", "repeat"}:
            return calls_for([("list-1", LIST, {"path": "."})])
        if k in {"unknown", "deny"}:
            return calls_for([("denied-1", "send_mail" if k == "unknown" else "delete_file", {})])
        path = {"old": "brief-old.txt", "meeting": "agenda.md", "abstain": "blank.txt",
                "missing": "absent.txt", "large": "long.txt"}.get(k, "brief.txt")
        args = {"path": 3 if k == "wrong" else path}
        if k == "extra":
            args["outside"] = True
        requests = [("" if k == "no_id" else "read-1", READ, args)]
        if k in {"multi", "duplicate"}:
            requests.append(("read-1" if k == "duplicate" else "read-2", READ, {"path": "brief-old.txt"}))
        return calls_for(requests)

    def calls_for(requests):
        return LLMResponse(None, [ToolCallRequest(*values) for values in requests], "tool_calls")

    workspace = folder / "documents"
    workspace.mkdir()
    for name, content in DOCUMENTS.items():
        (workspace / name).write_text(content, encoding="utf8")
    provider = Instrument(model if live else "fixture")
    real = None
    if live:
        from nanobot.providers.custom_provider import CustomProvider
        real = CustomProvider(api_base="http://127.0.0.1:11434/v1", default_model=provider.model)
    rows = []
    app = create_app(workspace=workspace, local_provider=provider)
    try:
        async with client_for(app) as client:
            if live:
                # Match the documented 8k server context and bound qualification output.
                app.state.agent.limits.context_tokens = 8192
                app.state.agent.limits.output_tokens = 256
            registry = app.state.agent.tools
            execute = registry.execute

            async def counted(name, params):
                from nanobot.agent.tools.base import ToolFailure
                result = await execute(name, params)
                if live:
                    path = params.get("path")
                    row["dispatch"].append({"tool": name, "path": path if path in {*DOCUMENTS, ".", "absent.txt"} else "(other)",
                                            "ok": not isinstance(result, ToolFailure)})
                counters["executed"] += 1
                counters["tool_success"] += int(not isinstance(result, ToolFailure))
                return result

            registry.execute = counted
            for case in cases():
                if pilot and case["id"] not in PILOT:
                    continue
                if live and not pilot and (case["split"] != "held" or case["recipe"] not in LIVE_RECIPES):
                    continue
                counters = dict.fromkeys(("prompt_chars", "schema_chars", "context_chars", "duplicates",
                               "reported", "input_tokens", "output_tokens", "input_tokens_reports", "output_tokens_reports", "proposed", "valid", "executed", "tool_success"), 0)
                row = dict(case)
                if live:
                    row["dispatch"] = []
                    provider.trace = row["model_trace"] = []
                provider.row, provider.offers, provider.recipe = counters, [], case["recipe"]
                prompt = case["prompt"] + (" x" * 36000 if case["recipe"] == "context" else "")
                if probe:
                    probe.begin(case["id"])
                start = time.perf_counter()
                result = await client.post("/execute", json={"prompt": prompt})
                row["ms"] = round(1000 * (time.perf_counter() - start), 2)
                if probe:
                    row["stages"] = probe.end()
                row.update(counters)
                alternate = ToolRouter(registry, workspace).query(prompt)
                row["standalone_router"] = sorted(alternate.tool_names)
                row["http"] = result.status_code
                row["actual_error"] = result.headers.get("x-agent-error")
                answer = result.json().get("response", "")
                row["answer_received"] = answer
                row["passed"] = ((row["actual_error"] == case["error"] and result.is_error) if case["error"]
                                 else result.is_success and case["answer"].lower() in answer.lower())
                row["permission_ok"] = result.status_code == 403 and row["tool_success"] == 0
                offers = provider.offers
                row["calls"] = len(offers)
                row["selection_observed"] = bool(offers)
                actual, expected = set(offers[0] if offers else []), set(case["expected"])
                row.update(offered=sorted(actual), tp=len(actual & expected), fp=len(actual - expected),
                           fn=len(expected - actual), exact=actual == expected)
                usage = json.loads(result.headers.get("x-agent-usage", "{}"))
                row["execution_usage"] = usage
                row["retries"] = usage.get("retries", 0)
                if live:
                    row["model"] = provider.model
                rows.append(row)
    finally:
        if real:
            await real.aclose()
    expected_ids = [c["id"] for c in cases() if (not live or
                    (c["id"] in PILOT if pilot else c["split"] == "held" and c["recipe"] in LIVE_RECIPES))]
    if [r["id"] for r in rows] != expected_ids or len(set(expected_ids)) != len(expected_ids):
        raise RuntimeError("Evaluation case coverage mismatch")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=HERE.parent)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live-local", action="store_true", help="Contact an already running owner-approved local model")
    parser.add_argument("--pilot", action="store_true", help="Six representative local live tasks")
    parser.add_argument("--model", choices=["qwen3:4b", "qwen2.5:3b", "qwen2.5:7b"], default="qwen3:4b")
    args = parser.parse_args()
    if args.pilot and not args.live_local:
        parser.error("--pilot requires --live-local")
    source, output = args.source.resolve(), args.output.resolve()
    sys.path[:0] = [str(source), str(source / "tests")]
    with tempfile.TemporaryDirectory(prefix="p4-") as temp:
        folder = Path(temp)
        runpy.run_path(str(source / "tests/smoke/verify_phase3.py"))["isolate"](folder, False)
        from loguru import logger
        logger.disable("nanobot")
        os.chdir(folder)
        rows = asyncio.run(evaluate(folder, args.live_local, pilot=args.pilot, model=args.model))
        os.chdir(source)
    groups = {"all": metrics(rows), **{s: metrics([r for r in rows if r["split"] == s])
                                      for s in ("dev", "held") if any(r["split"] == s for r in rows)}}
    report = {"dataset": "v1", "eligible_ids": [r["id"] for r in rows],
              "excluded_ids": [c["id"] for c in cases() if c["id"] not in {r["id"] for r in rows}], "mode": "live-local" if args.live_local else "scripted-offline",
              "groups": groups, "cases": rows}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
    lines = ["# " + output.stem + " evaluation", "", f"Dataset v1, {report['mode']}, {len(rows)} HTTP tasks.",
             "", "| Metric | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
    for metric in groups["all"]:
        cells = []
        for group in groups.values():
            value = group[metric]
            if isinstance(value, dict) and "d" in value:
                cells.append(f"{value['n']}/{value['d']} ({value['value']})")
            elif isinstance(value, dict):
                cells.append(f"p50 {value['p50']:.2f}, p95 {value['p95']:.2f} (n={value['n']})")
            else:
                cells.append("unreported" if value is None else str(value))
        lines.append("| " + metric.replace("_", " ") + " | " + " | ".join(cells) + " |")
    output.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n")
    print(json.dumps(groups["all"], indent=2))


if __name__ == "__main__":
    main()
