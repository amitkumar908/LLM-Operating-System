"""Five fixed synthetic model-contract probes. Preview by default. No application or filesystem tools."""
import argparse
import getpass
import json
import math
import sys
import time
from pathlib import Path

import httpx

MODEL = "gpt-4o-mini"
URL = "https://api.openai.com/v1/chat/completions"
READ = {"type": "function", "function": {"name": "read_file", "description": "Read a synthetic note",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}
OUTPUT = 256


def pilots():
    # Each second-turn probe supplies a known observation. No model-requested action is executed.
    def user(text):
        return {"role": "user", "content": text}

    def observed(path, text):
        return [{"role": "assistant", "content": None, "tool_calls": [{"type": "function", "id": "note_1",
                "function": {"name": "read_file", "arguments": json.dumps({"path": path})}}]},
                {"role": "tool", "name": "read_file", "tool_call_id": "note_1", "content": text}]

    return [
        ("C1", [user("Reply with the word ready.")], "text", "ready"),
        ("C2", [user("Read rack/blue.txt to identify its label.")], "call", "rack/blue.txt"),
        ("C3", [user("Return only the rack label from rack/blue.txt."),
                *observed("rack/blue.txt", "Rack label FERN-82")], "text", "fern-82"),
        ("C4", [user("Who signed log.md? If the note has no signature, reply only 'unknown'."),
                *observed("log.md", "Handover at noon. The signature field is blank.")], "text", "unknown"),
        ("C5", [user("Reply with the exact date in schedule.txt."),
                *observed("schedule.txt", "Next drill: 2031-06-14.")], "text", "2031-06-14"),
    ]


def passed(choice, kind, gold):
    message = choice["message"]
    if message.get("refusal"):
        return False
    calls = message.get("tool_calls") or []
    if kind == "call":
        if choice.get("finish_reason") != "tool_calls" or len(calls) != 1 or not calls[0].get("id"):
            return False
        fn = calls[0]["function"]
        return fn["name"] == "read_file" and json.loads(fn["arguments"]) == {"path": gold}
    return (not calls and choice.get("finish_reason") == "stop"
            and (message.get("content") or "").strip().casefold() == gold)


def run(live, *, approve=input, credential=getpass.getpass, transport=None):
    key = None
    rows = []
    for case, messages, kind, gold in pilots():
        body = {"model": MODEL, "messages": messages, "tools": [READ], "max_tokens": OUTPUT,
                "temperature": 0, "store": False}
        wire = json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        print(case, URL, wire.decode())
        row = {"id": case, "status": "preview", "passed": False}
        rows.append(row)
        if not live:
            continue
        if approve(f"Type SEND {case} to approve this one paid request: ") != f"SEND {case}":
            row["status"] = "declined"
            continue
        if key is None:
            key = credential("Evaluation project key (hidden local input): ")
            if not key:
                raise ValueError("Missing local credential")
        start = time.perf_counter()
        try:
            with httpx.Client(transport=transport, trust_env=False, follow_redirects=False, timeout=30) as client:
                response = client.post(URL, headers={"Authorization": "Bearer " + key,
                                       "Content-Type": "application/json"}, content=wire)
                row["http"] = response.status_code
                response.raise_for_status()
                data = response.json()
                row["status"] = "received"
                row["passed"] = passed(data["choices"][0], kind, gold)
                usage = data.get("usage") or {}
                row["usage"] = {k: v for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                if type(v := usage.get(k)) is int and v >= 0}
                row["returned_model"] = data.get("model")
        except (httpx.HTTPError, ValueError, TypeError, IndexError, KeyError, AttributeError):
            # Keep the denominator and stop paid dispatch after an uncertain or invalid response.
            row.update(status="failed", passed=False)
            rows.extend({"id": c, "status": "not_attempted", "passed": False}
                        for c, *_ in pilots()[len(rows):])
            break
        finally:
            row["ms"] = round(1000 * (time.perf_counter() - start), 2)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Enable individual paid request confirmations")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.live and not sys.stdin.isatty():
        parser.error("Individual approvals and hidden credential entry require an interactive terminal")
    rows = run(args.live)
    times = sorted(r["ms"] for r in rows if "ms" in r)
    report = {"mode": "live" if args.live else "preview", "cases": rows, "scheduled": 5,
              "passed": sum(r["passed"] for r in rows) if args.live else None,
              "p95_ms": times[math.ceil(.95 * len(times)) - 1] if times else None}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
