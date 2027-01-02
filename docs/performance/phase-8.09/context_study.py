"""Trace deterministic request envelopes and compare complete-turn fitting on identical inputs."""

import json
import sys
import tracemalloc
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import original, private, save, stats, timed

# isort: split
from ai_audit import run as flow
from nanobot.agent import inference
from nanobot.providers.errors import InferenceError
from p5_review import scale
from phase5 import context_comparison


def wire(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf8")


def inputs(n):
    messages = [
        {
            "role": "system",
            "content": "Read the available record and cite only authorized sources.",
        }
    ]
    for i in range(n):
        messages.append(
            {
                "role": "user",
                "content": f'Field survey {i}: जल "α". ' + "Daily survey. " * 9,
            }
        )
        if i % 3 == 0:
            messages.extend(
                [
                    {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": str(i),
                                "type": "function",
                                "function": {"name": "read_file", "arguments": "{}"},
                            }
                        ],
                    },
                    {
                        "role": "tool",
                        "tool_call_id": str(i),
                        "content": "Survey observation. " * 9,
                    },
                ]
            )
        messages.append({"role": "assistant", "content": f"Survey {i} recorded."})
    messages.append({"role": "user", "content": "Summarize the survey."})
    schemas = [
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read the selected file",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                },
            },
        }
    ]
    return messages, schemas


class MixedCounter:
    def count_input_tokens(self, messages, tools, model):
        return len(messages) * 13 if len(messages) % 5 == 0 else None


def fit_result(fn, msg, tools, cap, provider=None):
    usage = inference.Usage()
    try:
        window, count = fn(msg, tools, provider, "fixture", cap, usage)
        return window, count, usage.count_method
    except InferenceError as e:
        return e.code, usage.count_method


def study(root, arm):
    old = original("nanobot.agent.inference", "fit")
    current = inference.fit
    funcs = (
        {"original": old, "candidate": current} if arm == "final" else {"original": old}
    )
    result = {}
    for n, cap, label in (
        (1, 4096, "short"),
        (16, 8192, "fits"),
        (16, 1792, "retained_history"),
        (48, 1792, "stress"),
    ):
        msg, tools = inputs(n)
        expected = fit_result(old, msg, tools, cap)
        rows = {k: [] for k in funcs}
        for i in range(61):
            for key in list(funcs) if i % 2 else list(funcs)[::-1]:
                ms, actual = timed(
                    lambda key=key, msg=msg, tools=tools, cap=cap: fit_result(
                        funcs[key], msg, tools, cap
                    )
                )
                assert actual == expected
                if i:
                    rows[key].append(ms)
        peaks = {}
        for key, fn in funcs.items():
            tracemalloc.start()
            fit_result(fn, msg, tools, cap)
            peaks[key] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        result[label] = {
            "ms": {k: {"samples": v, "summary": stats(v)} for k, v in rows.items()},
            "traced_peak_bytes": peaks,
            "input_messages": len(msg),
            "output_messages": len(expected[0]),
            "wire_bytes": len(wire([expected[0], tools])),
            "estimator_units": expected[1],
            "method": expected[2],
        }
    msg, schemas = inputs(12)
    checks = 0
    for t in ([], schemas):
        for provider in (None, MixedCounter()):
            # One unit either side of each exact byte-estimator boundary.
            budgets = {0, 1, 100000}
            for i, m in enumerate(msg):
                if m["role"] == "user":
                    window = [msg[0], *msg[i:]]
                    cost = len(wire([window, t])) + 8 * len(window) + 16
                    budgets.update((cost - 1, cost, cost + 1))
            for budget in budgets:
                assert fit_result(old, msg, t, budget, provider) == fit_result(
                    current, msg, t, budget, provider
                )
                checks += 1
    result["boundary_checks"] = checks
    store = scale.store_at(root, "context")
    try:
        result["database_context"] = context_comparison(store)
    finally:
        store.close()
    # Separately instrument the frozen requests; save only aggregate envelope sizes.
    total = Counter()
    envelopes = []
    schema_sizes = []
    models = inference.request_model

    async def observed(
        provider, request, audit, limits, usage, reserve, deadline, sleep
    ):
        names = [s["function"]["name"] for s in request.tools or []]
        total["envelopes"] += 1
        total["with_tools" if names else "without_tools"] += 1
        total["duplicate_schema_names"] += len(names) - len(set(names))
        total["repeated_identical_messages_within_envelope"] += len(
            request.messages
        ) - len({wire(m) for m in request.messages})
        envelopes.append(len(wire([request.messages, request.tools])))
        schema_sizes.append(len(wire(request.tools)))
        before = usage.calls
        try:
            return await models(
                provider, request, audit, limits, usage, reserve, deadline, sleep
            )
        finally:
            total["provider_attempts"] += usage.calls - before

    folder = root / "ai"
    folder.mkdir()
    with patch.object(inference, "request_model", observed):
        result["orchestration"] = flow(folder)
    result["observed"] = {
        "counts": dict(total),
        "envelope_bytes": stats(envelopes),
        "schema_bytes": stats(schema_sizes),
        "live_provider_usage": None,
    }
    return result


if __name__ == "__main__":
    arm = sys.argv[1]
    with private() as root:
        fn = (
            original("nanobot.agent.inference", "fit")
            if arm == "baseline"
            else inference.fit
        )
        with patch.object(inference, "fit", fn), patch("phase5.fit", fn):
            save(HERE / (arm + ".json"), study(root, arm))
