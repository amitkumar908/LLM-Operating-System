"""Replay schema selection against the checked-in Phase 4.2 routing expectations."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "llm-os"
sys.path.insert(0, str(BACKEND))
from nanobot.agent.tool_router import requests

cases = BACKEND / "evals/v42"
expected = json.loads(
    (BACKEND / "evals/reports/checkpoint/routing42.json").read_text(encoding="utf8")
)
results = {}
for split, reference in expected.items():
    inputs = json.loads((cases / (split + ".json")).read_text(encoding="utf8"))
    by_id = {row["id"]: row for row in reference}
    assert set(by_id) == {row[0] for row in inputs}
    missed = []
    for case_id, _, prompt, *_ in inputs:
        selected, _, _ = requests(prompt)
        if selected != set(by_id[case_id]["expected"]):
            missed.append(case_id)
    results[split] = {"total": len(inputs), "passed": len(inputs) - len(missed), "missed": missed}
(HERE / "routing.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
print(results)
assert all(not row["missed"] for row in results.values())
