"""Compare frozen ranks, spans and citation counts, excluding machine-dependent timings."""

import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EVAL = ROOT / "llm-os/evals"


def run(script, args, out, arm):
    command = [str(EVAL / script)] if arm == "final" else [__file__, "original", script]
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-X",
            "utf8",
            *command,
            *args,
            "--output",
            str(out),
        ],
        cwd=ROOT,
        check=True,
    )
    return json.loads(out.read_text(encoding="utf8"))


if __name__ == "__main__":
    arm = sys.argv[1]
    if arm == "original":
        sys.path.insert(0, str(HERE.with_name("phase-8.04")))
        from fixture import original
        from nanobot.session import retrieval

        script = str(EVAL / sys.argv[2])
        sys.argv = [script, *sys.argv[3:]]
        with patch.object(
            retrieval, "chunks", original("nanobot.session.retrieval", "chunks")
        ):
            runpy.run_path(script, run_name="__main__")
        raise SystemExit(0)
    assert arm in ("baseline", "final")
    report = {}
    with tempfile.TemporaryDirectory() as tmp:
        for split in ("development", "confirmation"):
            data = run(
                "p5_review/ranking.py",
                ["--split", split],
                Path(tmp) / "score.json",
                arm,
            )
            report[split] = data
        data = run("phase5.py", [], Path(tmp) / "original.json", arm)
        for mode in ("native", "fallback"):
            report[mode] = {
                k: {a: b for a, b in data[mode][k].items() if "ms" not in a}
                for k in ("development", "held")
            }
        report["original_fixture_sha256"] = data["fixture_sha256"]
    if arm != "baseline":
        assert report == json.loads(
            (HERE / "quality-baseline.json").read_text(encoding="utf8")
        )
    (HERE / ("quality-" + arm + ".json")).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
