"""Replay frozen routing probes and scripted HTTP contracts against a selected checkout."""
import argparse
import asyncio
import csv
import hashlib
import json
import re
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = {
    "discovery": "52e0e21c22f1bb7b3aea75773ae2ff811a4b6c7d3bd0e74a04b8e0a0b0d19177",
    "confirmation": "514d89bf650c4f59adbb88a81acecc61b5f4d05957a2cdd6b51c45c3267808c7",
}
TOOLS = {"L": "list_dir", "R": "read_file"}
# Wire stimuli only. The provider never receives a row, label, expected answer or scoring function.
STIMULI = {"D31": ["lookup"], "D32": [503, "text"], "D33": [401], "D34": ["text"],
           "H17": ["lookup", "echo"], "H18": ["quota"], "H19": [503, 503], "H20": ["blank"]}


def dataset(split):
    raw = (HERE / "v2" / f"{split}.tsv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FROZEN[split]:
        raise ValueError("Frozen corpus changed")
    rows = list(csv.DictReader(raw.decode().splitlines(), delimiter="\t"))
    if len({r["prompt"].casefold() for r in rows}) != len(rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate prompt or ID")
    return rows


async def replay(split, folder):
    import httpx
    from phase2_support import FixtureProvider, client_for

    from nanobot.agent.tool_router import ToolRouter
    from nanobot.api.application import create_app
    from nanobot.providers.base import LLMResponse, ToolCallRequest

    class Wire(FixtureProvider):
        async def chat(self, messages, **kwargs):
            self.attempts += 1
            event = next(self.events, "unexpected")
            if isinstance(event, int) or event == "quota":
                status = 429 if event == "quota" else event
                response = httpx.Response(status, request=httpx.Request("POST", "http://localhost"),
                                          json={"error": {"code": "insufficient_quota" if event == "quota" else "busy"}})
                response.raise_for_status()
            if event == "lookup":
                path = re.search(r"[\w/-]+\.(?:txt|md)", messages[-1]["content"])[0]
                return LLMResponse(None, [ToolCallRequest("lookup", "read_file", {"path": path})], "tool_calls")
            if event == "echo":
                return LLMResponse(messages[-1]["content"])
            return LLMResponse({"blank": "", "text": "Good morning"}.get(event, "unexpected"))

    docs = folder / "docs"
    (docs / "rack").mkdir(parents=True)
    (docs / "rack/blue.txt").write_text("Rack label FERN-82", encoding="utf8")
    wire = Wire()
    app = create_app(workspace=docs, local_provider=wire)
    rows = dataset(split)
    async with client_for(app) as client:
        router = ToolRouter(app.state.agent.tools, docs)
        for row in rows:
            prompt = row["prompt"]
            if row["kind"] != "http":
                predicted = set(router.query(prompt).tool_names)
                wanted = {TOOLS[key] for key in row["gold"] if key != "-"}
                row.update(predicted=sorted(predicted), tp=len(predicted & wanted), fp=len(predicted - wanted),
                           fn=len(wanted - predicted), passed=predicted == wanted)
                continue
            wire.events = iter(STIMULI[row["id"]])
            wire.attempts = 0
            if row["id"] == "D34":
                prompt += " The offline sample repeats." * 4000
            response = await client.post("/execute", json={"prompt": prompt})
            code = response.headers.get("x-agent-error")
            content = response.json().get("response")
            calls = wire.attempts
            gold = row["gold"]
            attempts = {"context_limit": 0, "ok_grounded": 2, "ok_after_retry": 2, "unavailable": 2}.get(gold, 1)
            if gold.startswith("ok_"):
                observed = {"ok_grounded": "Rack label FERN-82", "ok_after_retry": "Good morning"}[gold]
                ok = response.is_success and content == observed
            else:
                ok = response.is_error and code == gold
            row.update(http=response.status_code, code=code, calls=calls, passed=ok and calls == attempts)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=list(FROZEN), required=True)
    parser.add_argument("--source", type=Path, default=HERE.parent)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    sys.path[:0] = [str(source), str(source / "tests")]
    with tempfile.TemporaryDirectory(prefix="v2-") as temp:
        root = Path(temp)
        runpy.run_path(str(source / "tests/smoke/verify_phase3.py"))["isolate"](root, False)
        from loguru import logger
        logger.disable("nanobot")
        rows = asyncio.run(replay(args.split, root))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf8")
    print(f"{sum(row['passed'] for row in rows)}/{len(rows)}; failed IDs",
          [r["id"] for r in rows if not r["passed"]])


if __name__ == "__main__":
    main()
