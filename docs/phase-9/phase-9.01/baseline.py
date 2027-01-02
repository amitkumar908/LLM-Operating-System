"""Time approved rehearsal edits on deterministic documents. Never persist their contents."""

import asyncio
import json
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACK = ROOT / "llm-os"
sys.path[:0] = [str(BACK), str(BACK / "tests"), str(BACK / "tests/smoke")]


def samples():
    return {
        "short_english": "Rehearse a change.",
        "long": "one two three\n" * 600,
        "hindi": "\u0928\u092e\u0938\u094d\u0924\u0947",
        "hinglish": "Aaj file review karna hai.",
        "unicode": "caf\u00e9 / e\u0301 / \u6f22",
        "emoji": "\U0001f642\U0001f680",
        "markdown": "# Review\n\n- item\n",
        "crlf": "one\r\ntwo\r\n",
        "lf": "one\ntwo\n",
        "empty": "",
        "near_limit": "x" * 32768,
    }


def distribution(values):
    v = sorted(values)
    med = statistics.median(v)
    return {
        "n": len(v),
        "median_ms": round(med, 4),
        "p95_ms": round(v[math.ceil(len(v) * 0.95) - 1], 4),
        "min_ms": round(v[0], 4),
        "max_ms": round(v[-1], 4),
        "mad_ms": round(statistics.median(abs(x - med) for x in v), 4),
    }


async def measured(call):
    start = time.perf_counter_ns()
    res = await call
    return res, (time.perf_counter_ns() - start) / 1e6


async def proposal(client, **fields):
    r = await client.post(
        "/actions", json=fields, headers={"Idempotency-Key": str(uuid4())}
    )
    r.raise_for_status()
    return r.json()


async def confirm(client, item, choice="approve"):
    return await client.post(
        "/actions/" + item["run"] + "/" + choice, json={"approval": item["approval"]}
    )


async def baseline():
    from nanobot.api.application import create_app
    from phase2_support import client_for

    app = create_app(rehearsal=True)
    coverage = {}
    results = {}
    async with client_for(app) as client:
        path = app.state.workspace / "example.md"
        for name, text in samples().items():
            path.write_bytes(text.encode())
            edit = await proposal(
                client, operation="edit", target=path.name, content="edited"
            )
            (await confirm(client, edit)).raise_for_status()
            run = (await client.get("/runs/" + edit["run"])).json()
            assert run["status"] == "completed"
            assert (
                await client.get("/runs/" + edit["run"] + "/approval")
            ).status_code == 404
            assert not any(
                key in run for key in ("before", "original", "snapshot", "after")
            )
            repair = await proposal(
                client, operation="edit", target=path.name, content=text
            )
            (await confirm(client, repair)).raise_for_status()
            assert path.read_bytes() == text.encode()
            coverage[name] = {
                "bytes": len(text.encode()),
                "exact_with_external_original": True,
                "consumed_preview_unavailable": True,
            }
        for label in ("short_english", "long", "near_limit"):
            text = samples()[label]
            captures = {
                "edit_preview": [],
                "edit_approval": [],
                "manual_preview": [],
                "manual_approval": [],
                "manual_recovery": [],
            }
            for i in range(21):
                path.write_bytes(text.encode())
                edit, prep = await measured(
                    proposal(client, operation="edit", target=path.name, content="B")
                )
                res, apply = await measured(confirm(client, edit))
                res.raise_for_status()
                preview, start = await measured(
                    proposal(client, operation="edit", target=path.name, content=text)
                )
                res, finish = await measured(confirm(client, preview))
                res.raise_for_status()
                assert path.read_bytes() == text.encode()
                if i:
                    for k, v in zip(
                        captures,
                        (prep, apply, start, finish, start + finish),
                        strict=True,
                    ):
                        captures[k].append(v)
            results[label] = {k: distribution(v) for k, v in captures.items()}
    return {
        "checkpoint": "58e170df75b9c87d566abb72ff125f028fbf6b52",
        "fixture_cases": coverage,
        "measurements": results,
        "unit": "local in-process authenticated HTTP ms; excludes human time",
        "manual_recovery_approvals": 1,
        "manual_recovery_http_operations": 2,
        "manual_recovery_without_prior_bytes": "No supported retrieval of the consumed before-image",
    }


if __name__ == "__main__":
    from verify_phase3 import isolate

    with tempfile.TemporaryDirectory(prefix="p9-baseline-") as tmp:
        isolate(Path(tmp) / "profile", False)
        result = asyncio.run(baseline())
    (HERE / "baseline.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
