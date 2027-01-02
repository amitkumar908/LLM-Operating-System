"""Compare actual ranks, exclusions and citation scores on the frozen retrieval fixtures."""

import json
import runpy
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.with_name("phase-8.08")
run = runpy.run_path(str(OLD / "quality.py"))["run"]
expected = json.loads((OLD / "quality-baseline.json").read_text(encoding="utf8"))
with tempfile.TemporaryDirectory() as directory:
    out = Path(directory) / "score.json"
    report = {
        split: run("p5_review/ranking.py", ["--split", split], out, "final")
        for split in ("development", "confirmation")
    }
    score = run("phase5.py", [], out, "final")
    for mode in ("native", "fallback"):
        report[mode] = {
            k: {a: b for a, b in score[mode][k].items() if "ms" not in a}
            for k in ("development", "held")
        }
    report["original_fixture_sha256"] = score["fixture_sha256"]
    comparison = {k: expected[k] == v for k, v in report.items()}
    (HERE / "quality.json").write_text(
        json.dumps(
            {"exact_baseline_comparison": comparison, "results": report}, indent=2
        )
        + "\n",
        encoding="utf8",
    )
    assert all(comparison.values())
