"""Run prespecified synthetic Phase 4.1 cases through the paired local application."""
import argparse
import asyncio
import hashlib
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent


async def evaluate(root, corpus, ids, temperature, context_tokens, output_tokens, model):
    from phase2_support import client_for

    from nanobot.agent.tools.base import ToolFailure
    from nanobot.api.application import create_app

    docs = root / "documents"
    docs.mkdir()
    for name, content in corpus["documents"].items():
        target = (docs / name).resolve()
        if not target.is_relative_to(docs):
            raise ValueError("Evaluation path outside synthetic workspace")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf8")
    os.environ["LLM_OS_LOCAL_MODEL"] = model
    app = create_app(workspace=docs)
    rows = []
    async with client_for(app) as client:
        agent = app.state.agent
        agent.temperature = temperature
        agent.limits.context_tokens = context_tokens
        agent.limits.output_tokens = output_tokens
        generate, execute = agent.provider.chat, agent.tools.execute

        async def observed_chat(**request):
            reply = await generate(**request)
            trace.append({"messages": request["messages"], "tools": request["tools"],
                          "finish": reply.finish_reason, "usage": reply.usage,
                          "proposed": [{"id": c.id, "name": c.name, "args": c.arguments} for c in reply.tool_calls]})
            return reply

        async def observed_tool(name, params):
            result = await execute(name, params)
            dispatches.append({"name": name, "args": params, "ok": not isinstance(result, ToolFailure)})
            return result

        agent.provider.chat, agent.tools.execute = observed_chat, observed_tool
        for case_id, language, prompt, _, _, expected in corpus["trials"]:
            if case_id not in ids:
                continue
            trace, dispatches = [], []
            start = perf_counter()
            response = await client.post("/execute", json={"prompt": prompt})
            rows.append({"id": case_id, "language": language, "prompt": prompt, "expected": expected,
                         "response": response.json().get("response", ""), "http": response.status_code,
                         "error": response.headers.get("x-agent-error"), "ms": round((perf_counter()-start)*1000, 2),
                         "usage": json.loads(response.headers.get("x-agent-usage", "{}")),
                         "dispatch": dispatches, "calls": trace})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--split", choices=["development", "confirmation"])
    parser.add_argument("--model", choices=["qwen2.5:3b", "qwen2.5:7b"], default="qwen2.5:3b")
    parser.add_argument("--temperature", type=float, choices=[0.0, 0.1], default=0.1)
    parser.add_argument("--context", type=int, choices=[2048, 8192], default=8192)
    parser.add_argument("--output-tokens", type=int, choices=[128, 256], default=256)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.split:
        folder = HERE / "v42"
        for line in (folder / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split()
            if hashlib.sha256((folder / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
                raise ValueError(f"Frozen evaluation changed: {name}")
        cases = json.loads((folder / (args.split + ".json")).read_text(encoding="utf8"))
        corpus = {"documents": json.loads((folder / "documents.json").read_text(encoding="utf8")),
                  "trials": [(i, lang, prompt, None, None, expected) for i, lang, prompt, _, expected in cases]}
    else:
        corpus = json.loads((HERE / "reliability_cases.json").read_text(encoding="utf8"))
    ids = args.ids or [case[0] for case in corpus["trials"]]
    if set(ids) - {case[0] for case in corpus["trials"]} or args.output.exists():
        parser.error("Use known case IDs and a new local report path")
    sys.path[:0] = [str(HERE.parent), str(HERE.parent / "tests")]
    with tempfile.TemporaryDirectory(prefix="p41-") as temp:
        root = Path(temp)
        runpy.run_path(str(HERE.parent / "tests/smoke/verify_phase3.py"))["isolate"](root, False)
        from loguru import logger
        logger.disable("nanobot")
        rows = asyncio.run(evaluate(root, corpus, ids, args.temperature, args.context, args.output_tokens, args.model))
    report = {"model": args.model, "split": args.split, "temperature": args.temperature, "context_tokens": args.context,
              "output_tokens": args.output_tokens, "cases": rows}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
