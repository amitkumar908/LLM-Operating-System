"""Repeat the same paired HTTP workload with offline timing hooks on a selected checkout."""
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
from collections import defaultdict
from contextlib import ExitStack
from functools import wraps
from importlib import resources
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TRANSIENT = {"recover", "unavailable", "rate", "timeout"}


def summary(values):
    if not values:
        return {"n": 0}
    values = sorted(values)

    def quantile(q):
        return values[math.ceil(q * len(values)) - 1]

    stats = dict(n=len(values), mean=statistics.mean(values), median=statistics.median(values),
                 p90=quantile(.9), p95=quantile(.95), min=values[0], max=values[-1])
    if len(values) >= 100:
        stats["p99"] = quantile(.99)
    return {k: round(v, 5) if isinstance(v, float) else v for k, v in stats.items()}


class Probe:
    def __init__(self):
        self.current = None
        self.samples = defaultdict(list)
        self.capture = False
        self.payloads = []
        self.first_wire = {}

    def begin(self, case_id):
        self.case_id = case_id
        self.current = defaultdict(float)

    def end(self):
        stages, self.current = self.current, None
        return dict(stages)

    def wire(self, messages, tools):
        if self.capture:
            wire = json.dumps([messages, tools], ensure_ascii=False, separators=(",", ":"))
            self.payloads.append(wire)
            if self.case_id in {"v1-25", "v1-29", "v1-33", "v1-36", "v1-39", "v1-40", "v1-43"}:
                self.first_wire.setdefault(self.case_id, wire)

    def record(self, name, started):
        if self.current is not None:
            elapsed = 1000 * (time.perf_counter() - started)
            self.samples[name].append(elapsed)
            self.current[name] += elapsed

    def wrap(self, stack, obj, attr, label):
        original = getattr(obj, attr)

        @wraps(original)
        def timed(*args, **kwargs):
            if self.current is None:
                return original(*args, **kwargs)
            start = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                self.record(label, start)

        stack.enter_context(patch.object(obj, attr, timed))

    def install(self, stack):
        from nanobot.agent import loop, tool_router
        from nanobot.agent.context import ContextBuilder
        from nanobot.agent.tools import base

        self.wrap(stack, ContextBuilder, "build_messages", "build_messages")
        self.wrap(stack, tool_router.ToolRouter, "query", "router")
        self.wrap(stack, base.Tool, "validate_params", "schema_validation")
        # Time each actual policy decision on the HTTP/agent/tool path.
        for module in list(sys.modules.values()):
            if getattr(module, "__name__", "").startswith("nanobot.") and "decide" in vars(module):
                self.wrap(stack, module, "decide", "permission_decision")

        if hasattr(loop, "run_turn"):
            from nanobot.agent import inference
            self.wrap(stack, inference, "fit", "context_fit")
            self.wrap(stack, inference, "preflight", "batch_preflight")
            original = inference.request_model

            async def request_model(provider, request, audit, limits, usage, reserve, deadline, sleep):
                async def wait(seconds):
                    started = time.perf_counter()
                    try:
                        await sleep(seconds)
                    finally:
                        self.record("retry_wait", started)
                return await original(provider, request, audit, limits, usage, reserve, deadline, wait)

            stack.enter_context(patch.object(inference, "request_model", request_model))


async def profile(root, rounds):
    from runner import evaluate

    probe = Probe()
    rows = []
    with ExitStack() as stack:
        probe.install(stack)
        for i in range(rounds + 1):
            folder = root / f"round-{i}"
            folder.mkdir()
            # Capture and tokenize warmup inputs separately from timed rounds.
            probe.capture = i == 0
            batch = await evaluate(folder, False, probe=probe)
            if i == 0:
                probe.samples.clear()
                continue
            rows.extend(dict(r, repetition=i) for r in batch)

    from tokenizers import Tokenizer
    vocabulary = resources.files("litellm.litellm_core_utils.tokenizers").joinpath("deepseek_tokenizer.json")
    tokenizer = Tokenizer.from_str(vocabulary.read_text(encoding="utf8"))
    groups = {
        "all": rows,
        "no_retry": [r for r in rows if not r["retries"]],
        "retried": [r for r in rows if r["retries"]],
        "recovered": [r for r in rows if r["retries"] and r["http"] == 200],
        "permanent_fault_workload": [r for r in rows if r["error"] and r["recipe"] not in TRANSIENT],
        "recovery_workload": [r for r in rows if r["recipe"] == "recover"],
        "persistent_transient_workload": [r for r in rows if r["recipe"] in TRANSIENT - {"recover"}],
        "ordinary_workload": [r for r in rows if r["recipe"] not in TRANSIENT],
    }
    return {
        "rounds": rounds, "cases_per_round": 60, "unit": "ms",
        "http": {k: summary([r["ms"] for r in batch]) for k, batch in groups.items()},
        "http_less_measured_wait": {k: summary([max(0, r["ms"] - r["stages"].get("retry_wait", 0))
                                               for r in batch]) for k, batch in groups.items()},
        "per_round": [summary([r["ms"] for r in rows if r["repetition"] == i]) for i in range(1, rounds + 1)],
        "stage_per_invocation": {k: summary(v) for k, v in probe.samples.items()},
        "matched_first_calls": {key: {"wire_chars": len(wire), "deepseek_vocab_pieces": len(tokenizer.encode(wire).ids)}
                                for key, wire in probe.first_wire.items()},
        "warmup_wire_chars": summary([len(s) for s in probe.payloads]),
        "warmup_deepseek_vocab_pieces": summary([len(tokenizer.encode(s).ids) for s in probe.payloads]),
        "timed_outcome_counts": {"expected": sum(r["passed"] for r in rows), "total": len(rows)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=6)
    args = parser.parse_args()
    if args.rounds < 2:
        parser.error("At least two timed rounds are required")
    source, output = args.source.resolve(), args.output.resolve()
    sys.path[:0] = [str(HERE), str(source), str(source / "tests")]
    with tempfile.TemporaryDirectory(prefix="profile-") as temp:
        root = Path(temp)
        runpy.run_path(str(source / "tests/smoke/verify_phase3.py"))["isolate"](root, False)
        from loguru import logger
        logger.disable("nanobot")
        os.chdir(root)
        result = asyncio.run(profile(root, args.rounds))
        os.chdir(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(result["http"]["all"])


if __name__ == "__main__":
    main()
