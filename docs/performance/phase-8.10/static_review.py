"""Check the checkpoint against the inherited Ruff ledger and frozen production boundaries."""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def run(*args):
    return subprocess.run(args, cwd=ROOT, capture_output=True, check=False)


ruff = Path(sys.executable).with_name("ruff.exe")
raw = run(ruff, "check", "--no-cache", "--output-format", "json", ".")
actual = {
    (Path(r["filename"]).relative_to(ROOT).as_posix(), r["code"], r["location"]["row"])
    for r in json.loads(raw.stdout)
}
expected = {
    (r["file"], r["rule"], r["line"])
    for r in json.loads(
        (ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json").read_text()
    )
    if "Phase 6" in r["origin"]
}
runtime = "llm-os/nanobot/runtime.py"
head_blob = run("git", "rev-parse", "HEAD:" + runtime).stdout.strip()
working = run("git", "hash-object", "--path", runtime, runtime).stdout.strip()
assert head_blob == working
report = {
    "inherited_ruff": len(actual & expected),
    "new_ruff": sorted(actual - expected),
    "resolved_inherited": sorted(expected - actual),
    "runtime_git_blob": working.decode(),
    "frozen_eval_inputs": run(
        "git",
        "diff",
        "--exit-code",
        "HEAD",
        "--",
        "llm-os/evals",
        ":(exclude)llm-os/evals/p5_review/scale.py",
        ":(exclude)llm-os/evals/phase6.py",
        ":(exclude)llm-os/evals/profile_v1.py",
    ).returncode,
    "compile": run(
        sys.executable,
        "-I",
        "-m",
        "compileall",
        "-q",
        "llm-os/nanobot",
        "llm-os/tests",
        "llm-os/evals",
        "docs/performance",
    ).returncode,
    "whitespace": run("git", "diff", "--check").returncode,
}
(HERE / "static.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
assert actual == expected and not (
    report["compile"] or report["whitespace"] or report["frozen_eval_inputs"]
)
