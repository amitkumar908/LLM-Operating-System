"""Check sample independence, summaries, profile state, failure gates and final source."""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.with_name("phase-8.01")))
from bench import stats


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8-sig"))


def pairs(rows, first):
    assert len(rows) == 40
    for i in range(20):
        pair = rows[2 * i : 2 * i + 2]
        assert {r["arm"] for r in pair} == {"baseline", "candidate"}
        assert all(r["pair"] == i for r in pair)
        assert (pair[0]["arm"] == first) == (i % 2 == 0)


def main():
    assert read("reproduction.json")["server_import_ms"]["n"] == 20
    assert len(read("before.json")["rows"]) == 20
    for series in (1, 2):
        result = read(f"series-{series}.json")
        rows = result["rows"]
        pairs(rows, "baseline" if series == 1 else "candidate")
        for arm, summary in result["summary"].items():
            observations = [r for r in rows if r["arm"] == arm]
            assert all(
                r["sdk_at_readiness"] == (arm == "baseline") for r in observations
            )
            assert all(
                stats([r[key] for r in observations]) == summary[key] for key in summary
            )
            assert all(
                0
                < r["http_ready_ms"]
                < r["authenticated_health_ms"]
                < r["files_workflow_ms"]
                < r["provider_workflow_ms"]
                for r in observations
            )
    pairs(read("controls.json"), "baseline")
    for state in ("fresh", "revisit"):
        pairs([r for r in read("desktop.json") if r["state"] == state], "baseline")
    for arm in ("baseline", "candidate"):
        assert read(f"trace-{arm}.json")
    faults = read("diagnostics.json")
    assert len(faults) == 6
    for r in faults:
        assert (
            r["constructed_before_restart"] == 1 and r["constructed_after_restart"] == 2
        )
        if r["fault"] != "healthy":
            assert r["selected_failure"] == 422
            assert r["unselected_health"] == (
                "error" if r["arm"] == "baseline" else "ok"
            )
    for group in ("candidate", "final", "static"):
        assert all(row["exit"] == 0 for row in read(f"checks-{group}.json").values())
    checklist = (HERE / "ACCEPTANCE.md").read_text(encoding="utf-8-sig")
    ids = [f"{i:02d}" for i in range(1, 41)]
    assert re.findall(r"^(\d\d)\. ", checklist, re.MULTILINE) == ids
    assert re.findall(r"^\| (\d\d) \| ", checklist, re.MULTILINE) == ids
    subprocess.run(
        ["git", "diff", "--exit-code", "HEAD", "--", "llm-os/nanobot"],
        cwd=ROOT,
        check=True,
    )
    print(
        "Verified two 20-pair series, controls, browser observations, diagnostics, regressions, 40 rows and rollback."
    )


if __name__ == "__main__":
    main()
