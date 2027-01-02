"""Check final retained sources, receipts, inherited diagnostics, evidence hashes and whitespace."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = "58e170df75b9c87d566abb72ff125f028fbf6b52"
APPENDED = {
    "PROJECT_MASTER_PLAN.md",
    "PHASE9_REVERSIBLE_ACTIONS_PLAN.md",
    "PHASE9_COMPLETION_REPORT.md",
    "REVERSIBLE_ACTIONS_ARCHITECTURE.md",
    "SYSTEM_ARCHITECTURE.md",
    "EXECUTION_ARCHITECTURE.md",
    "DATABASE_DESIGN.md",
}


def read(name):
    return json.loads((HERE / name).read_bytes())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    assert git("rev-parse", "HEAD").decode().strip() == REF
    assert not git("diff", "--cached", "--name-only")
    assert git(
        "diff", "HEAD", "--name-only", "--", "llm-os", "os_frontend"
    ).decode().splitlines() == ["llm-os/SECURITY.md"]
    assert not git(
        "ls-files", "--others", "--exclude-standard", "--", "llm-os", "os_frontend"
    )
    before = read("intake.json")["files"]
    lengths = {
        r["file"]: r["bytes"] for r in read("../phase-9.02/inventory.json")["files"]
    }
    for name, h in before.items():
        data = (ROOT / name).read_bytes()
        assert digest(data[: lengths[name]] if name in APPENDED else data) == h, name
    assert len(before) == 40

    ruff = Path(sys.executable).with_name("ruff.exe")
    run = subprocess.run(
        [ruff, "check", "--no-cache", "--output-format", "json", "."],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    baseline = json.loads(
        (ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json").read_bytes()
    )
    existing = {
        (x["file"], x["rule"], x["line"]) for x in baseline if "Phase 6" in x["origin"]
    }
    observed = {
        (
            Path(x["filename"]).relative_to(ROOT).as_posix(),
            x["code"],
            x["location"]["row"],
        )
        for x in json.loads(run.stdout)
    }
    assert observed == existing and len(observed) == 27, observed ^ existing
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "compileall",
            "-q",
            "docs/phase-9",
            "llm-os/nanobot",
            "llm-os/tests",
            "llm-os/evals",
        ],
        cwd=ROOT,
        check=True,
    )
    frontend = {}
    for name in ("commands", "windows"):
        tap = subprocess.check_output(
            ["node", "--test", "--test-reporter=tap", f"tests/{name}.test.mjs"],
            cwd=ROOT / "os_frontend",
            text=True,
        )
        frontend[name] = int(re.search(r"^# pass (\d+)$", tap, re.MULTILINE)[1])
        assert "# fail 0" in tap
    assert frontend == {"commands": 3, "windows": 7}
    r = read("regression.json")
    assert len(r["groups"]) == len(
        read("../phase-9.02/regression.json")["groups"]
    ) and all(g["exit"] == 0 for g in r["groups"].values())
    assert r["matched_frontend_outputs"] == 20 and r["model_visible"]["matching"] == 317
    assert r["groups"]["core"]["test_counts"] == ["513 passed", "1 skipped"]
    assert r["reflow"]["violations"] == 0
    previous = read("../phase-9.02/regression.json")
    assert set(r["groups"]) == set(previous["groups"])
    for mode in ("production", "development"):
        assert r["journeys_" + mode] == dict.fromkeys("ABCDEFG", True)
    assert all(r[key]["passed"] == 25 for key in ("handover_prod", "handover_dev"))
    for key in previous["frozen"]:
        for metric in ("total", "passed", "failed_ids"):
            assert r["frozen"][key].get(metric) == previous["frozen"][key].get(metric)
    cases = read("eligible.json")
    assert len(cases) == 11 and all(
        c["exact"] and c["consumed"] for c in cases.values()
    )
    assert len(read("recovery.json")) == 10
    assert len(read("review.json")["conflicts"]) == 16
    for size in read("paired.json").values():
        a, b = size["arms"]["phase8"], size["arms"]["candidate"]
        assert len(size["raw_pairs_ms"]["candidate"]) == 20 and all(
            row["exact"] for row in size["raw_pairs_ms"]["candidate"]
        )
        assert b["edit_approval"]["p95_ms"] - a["edit_approval"]["p95_ms"] <= 10
        assert b["recovery_approval"]["p95_ms"] - a["recovery_approval"]["p95_ms"] <= 10
        assert b["recovery_total"]["p95_ms"] <= 150
    stats = {
        "retained_revision": REF,
        "original_worktree_paths": len(before),
        "verified_original_prefixes": sorted(APPENDED),
        "original_paths_byte_identical": len(before) - len(APPENDED),
        "backend": r["groups"]["core"]["test_counts"],
        "frontend": frontend,
        "canonical_matching": 317,
        "matched_bundle_files": 20,
        "regression_groups": len(r["groups"]),
        "existing_ruff": len(observed),
        "new_ruff": 0,
        "python_compile": True,
        "whitespace": "tracked and untracked files checked",
    }
    (HERE / "static.json").write_text(
        json.dumps(stats, indent=2) + "\n", encoding="utf8"
    )
    untracked = set(
        git("ls-files", "--others", "--exclude-standard").decode().splitlines()
    )
    changed = set(git("diff", "HEAD", "--name-only").decode().splitlines()) | untracked
    inventory = HERE / "inventory.json"
    self_name = inventory.relative_to(ROOT).as_posix()
    permitted = {
        path.relative_to(ROOT).as_posix() for path in HERE.iterdir() if path.is_file()
    } | {"PHASE9_INDEPENDENT_REVIEW.md", self_name}
    assert changed - set(before) <= permitted
    details = []
    for rel in sorted((changed - set(before)) | APPENDED | {self_name}):
        row = {
            "file": rel,
            "change": "append preserving original bytes" if rel in APPENDED else "new",
        }
        if rel != self_name:
            data = (ROOT / rel).read_bytes()
            row.update(bytes=len(data), sha256=digest(data))
        details.append(row)
    inventory.write_text(
        json.dumps(
            {
                "retained_revision": REF,
                "prior_paths": 40,
                "modified_by_phase": len(APPENDED),
                "added_by_phase": len(details) - len(APPENDED),
                "inventory_excludes_own_digest": True,
                "files": details,
            },
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    git("diff", "--check")
    for rel in sorted(untracked | {self_name}):
        check = subprocess.run(
            [
                "git",
                "-c",
                "core.safecrlf=false",
                "diff",
                "--no-index",
                "--check",
                "--",
                "NUL",
                rel,
            ],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        assert check.returncode in (0, 1) and not check.stdout, (rel, check.stdout)
    return stats


if __name__ == "__main__":
    print(json.dumps(verify()))
