"""Compare repository lint output with its inherited ledger and verify frozen inputs."""

import json
import runpy
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
old = runpy.run_path(str(HERE.with_name("phase-8.02") / "regression.py"))
run, py, ruff = old["run"], old["PY"], old["RUFF"]
records = {}
dirs = [str(HERE.with_name("phase-8.0" + str(n))) for n in (4, 5, 6)]
run(
    "compile",
    [
        *py,
        "-m",
        "compileall",
        "-q",
        "llm-os/nanobot",
        "llm-os/tests",
        "llm-os/evals",
        *dirs,
    ],
    ROOT,
    records,
)
run("study_lint", [ruff, "check", "--no-cache", *dirs], ROOT, records)
result = subprocess.run(
    [ruff, "check", "--no-cache", "--output-format", "json", "."],
    cwd=ROOT,
    capture_output=True,
    check=False,
)
actual = sorted(
    (Path(x["filename"]).relative_to(ROOT).as_posix(), x["code"], x["location"]["row"])
    for x in json.loads(result.stdout)
)
expected = sorted(
    (x["file"], x["rule"], x["line"])
    for x in json.loads(
        (ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json").read_text()
    )
    if "Phase 6" in x["origin"]
)
records["ruff_ledger"] = {
    "exit": int(actual != expected),
    "inherited": len(set(expected) & set(actual)),
    "new": sorted(set(actual) - set(expected)),
}
run(
    "frozen_eval_inputs",
    [
        "git",
        "diff",
        "--exit-code",
        "HEAD",
        "--",
        "llm-os/evals",
        # Phase 8.01 added sample minima to these three performance samplers.
        ":(exclude)llm-os/evals/p5_review/scale.py",
        ":(exclude)llm-os/evals/phase6.py",
        ":(exclude)llm-os/evals/profile_v1.py",
    ],
    ROOT,
    records,
)
run(
    "sdk_initialization",
    ["git", "diff", "--exit-code", "HEAD", "--", "llm-os/nanobot/runtime.py"],
    ROOT,
    records,
)
run("whitespace", ["git", "diff", "--check"], ROOT, records)
for directory in map(Path, dirs):
    for file in directory.iterdir():
        if file.suffix in (".md", ".py", ".json"):
            assert not any(
                s.endswith((" ", "\t"))
                for s in file.read_text(encoding="utf8").splitlines()
            ), file.name
(HERE / "checks-static.json").write_text(
    json.dumps(records, indent=2) + "\n", encoding="utf8"
)
raise SystemExit(int(any(v["exit"] for v in records.values())))
