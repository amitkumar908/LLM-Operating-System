"""Check this batch's sources, frozen inputs, historic lint ledger and report links."""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PHASES = [HERE.with_name("phase-8.0" + str(n)) for n in (7, 8, 9)]
ruff = Path(sys.executable).with_name("ruff.exe")
records = {}


def check(key, cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
    records[key] = {"exit": p.returncode}
    if p.returncode:
        print(p.stdout.decode("utf8", errors="replace")[-1800:])


check(
    "python_compile",
    [
        sys.executable,
        "-I",
        "-m",
        "compileall",
        "-q",
        "llm-os/nanobot",
        "llm-os/tests",
        "llm-os/evals",
        *PHASES,
    ],
)
check("study_lint", [ruff, "check", "--no-cache", *PHASES])
report = subprocess.run(
    [ruff, "check", "--no-cache", "--output-format", "json", "."],
    cwd=ROOT,
    capture_output=True,
    check=False,
)
actual = {
    (Path(r["filename"]).relative_to(ROOT).as_posix(), r["code"], r["location"]["row"])
    for r in json.loads(report.stdout)
}
ledger = json.loads(
    (ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json").read_text()
)
expected = {
    (r["file"], r["rule"], r["line"]) for r in ledger if "Phase 6" in r["origin"]
}
records["lint"] = {
    "exit": int(actual != expected),
    "inherited": len(actual & expected),
    "new": sorted(actual - expected),
}
# Phase 8.01's three existing sampler modifications report distribution minima.
check(
    "frozen_evaluations",
    [
        "git",
        "diff",
        "--exit-code",
        "HEAD",
        "--",
        "llm-os/evals",
        ":(exclude)llm-os/evals/p5_review/scale.py",
        ":(exclude)llm-os/evals/phase6.py",
        ":(exclude)llm-os/evals/profile_v1.py",
    ],
)
check(
    "sdk_initialization",
    ["git", "diff", "--exit-code", "HEAD", "--", "llm-os/nanobot/runtime.py"],
)
check("whitespace", ["git", "diff", "--check"])
documents = [
    ROOT / "PHASE8_AI_RETRIEVAL_NOTIFICATION_REPORT.md",
    *(f for p in PHASES for f in p.glob("*.md")),
]
missing = []
for doc in documents:
    for target in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")):
        if not (doc.parent / target).exists():
            missing.append([doc.name, target])
records["local_report_links"] = {"exit": int(bool(missing)), "missing": missing}
(HERE / "checks-static.json").write_text(
    json.dumps(records, indent=2) + "\n", encoding="utf8"
)
raise SystemExit(int(any(v["exit"] for v in records.values())))
