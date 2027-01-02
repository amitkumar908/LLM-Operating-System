"""Check the retained source, inherited static-analysis identities and local result files."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = "58e170df75b9c87d566abb72ff125f028fbf6b52"
DOCS = {
    "PROJECT_MASTER_PLAN.md",
    "SYSTEM_ARCHITECTURE.md",
    "DATABASE_DESIGN.md",
    "EXECUTION_ARCHITECTURE.md",
    "API_REFERENCE.md",
    "llm-os/SECURITY.md",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    assert git("rev-parse", "HEAD").decode().strip() == REF and not git(
        "diff", "--cached", "--name-only"
    )
    tracked = set(git("diff", "HEAD", "--name-only").decode().splitlines())
    assert tracked == DOCS, tracked
    untracked = set(
        git("ls-files", "--others", "--exclude-standard").decode().splitlines()
    )
    assert all(
        f.startswith("docs/phase-9/")
        or f
        in {
            "PHASE9_REVERSIBLE_ACTIONS_PLAN.md",
            "REVERSIBLE_ACTIONS_ARCHITECTURE.md",
            "PHASE9_COMPLETION_REPORT.md",
        }
        for f in untracked
    )
    baseline = json.loads(
        (ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json").read_bytes()
    )
    existing = {
        (r["file"], r["rule"], r["line"]) for r in baseline if "Phase 6" in r["origin"]
    }
    run = subprocess.run(
        [
            Path(sys.executable).with_name("ruff.exe"),
            "check",
            "--no-cache",
            "--output-format",
            "json",
            ".",
        ],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    observed = {
        (
            Path(r["filename"]).relative_to(ROOT).as_posix(),
            r["code"],
            r["location"]["row"],
        )
        for r in json.loads(run.stdout)
    }
    assert observed == existing and len(observed) == 27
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
    subprocess.run(["git", "diff", "--check"], cwd=ROOT, check=True)
    # --no-index reports one for a difference, including an entirely new clean file.
    for f in sorted(untracked):
        r = subprocess.run(
            [
                "git",
                "-c",
                "core.safecrlf=false",
                "diff",
                "--no-index",
                "--check",
                "--",
                "NUL",
                f,
            ],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        assert r.returncode in (0, 1) and not r.stdout, (f, r.stdout)
    ledger_results = {}
    for phase in ("9.01", "9.02"):
        ledger = HERE.with_name("phase-" + phase) / "ACCEPTANCE.md"
        text = ledger.read_text(encoding="utf8")
        statuses = re.findall(
            r"^\| (\d\d) \| (Pass|Fail|Not demonstrated) \|", text, re.MULTILINE
        )
        assert [int(i) for i, s in statuses] == list(range(1, len(statuses) + 1))
        ledger_results[phase] = {
            s: sum(v == s for _, v in statuses)
            for s in ("Pass", "Fail", "Not demonstrated")
        }
    assert ledger_results["9.01"]["Pass"] == 20
    assert sum(ledger_results["9.02"].values()) == 60
    results = json.loads((HERE / "regression.json").read_bytes())
    assert all(c["exit"] == 0 for c in results["groups"].values())
    assert (
        results["model_visible"]["matching"] == 317
        and results["matched_frontend_outputs"] == 20
    )
    assert results["reflow"]["violations"] == 0
    assert results["groups"]["core"]["test_counts"] == ["513 passed", "1 skipped"]
    assert results["handover_prod"]["passed"] == results["handover_dev"]["passed"] == 25
    for name in ("journeys_production", "journeys_development"):
        assert all(results[name].values())
    trial = json.loads((HERE / "trial.json").read_bytes())
    assert len(trial["cases"]) == 11 and all(
        c["edited_preserved"] and not c["exact_restored"]
        for c in trial["cases"].values()
    )
    for p in [ROOT / f for f in tracked | untracked if f.endswith(".md")]:
        for dest in re.findall(
            r"\[[^\]\n]+\]\(([^)]+)\)", p.read_text(encoding="utf-8-sig")
        ):
            link = dest.split("#")[0]
            if link and not link.startswith(("https:", "http:", "mailto:", "file:")):
                linked = (p.parent / link).resolve()
                assert linked.exists() or linked in (
                    HERE / "static.json",
                    HERE / "inventory.json",
                ), (p.name, link)
    envelope = json.loads((HERE / "envelopes.json").read_bytes())
    assert envelope["phase8"]["orchestration_ms"]["p95"] < 150
    for value in json.loads((HERE / "paired.json").read_bytes()).values():
        arms = value["raw_pairs_ms"]
        assert len(arms["candidate"]) == len(arms["phase8"]) == 20
        assert all(r["exact"] for r in arms["phase8"]) and not any(
            r["exact"] for r in arms["candidate"]
        )
    tap = subprocess.check_output(
        [
            "node",
            "--test",
            "--test-reporter=tap",
            "tests/commands.test.mjs",
            "tests/windows.test.mjs",
        ],
        cwd=ROOT / "os_frontend",
        text=True,
    )
    assert "# pass 10" in tap and "# fail 0" in tap
    stats = {
        "frontend_unit_passes": 10,
        "head": REF,
        "tracked_documentation_changes": sorted(tracked),
        "inherited_ruff": len(observed),
        "new_ruff": 0,
        "compilation": "passed",
        "tracked_and_new_file_whitespace": "passed",
        "local_document_links": "passed",
        "phase_results": ledger_results,
        "regression_groups": len(results["groups"]),
        "production_changes": 0,
        "staged": 0,
    }
    (HERE / "static.json").write_text(
        json.dumps(stats, indent=2) + "\n", encoding="utf8"
    )
    names = sorted(
        tracked
        | untracked
        | {
            (HERE / "static.json").relative_to(ROOT).as_posix(),
            (HERE / "inventory.json").relative_to(ROOT).as_posix(),
        }
    )
    rows = []
    for f in names:
        if f == (HERE / "inventory.json").relative_to(ROOT).as_posix():
            continue
        p = ROOT / f
        rows.append(
            {
                "file": f,
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        )
    (HERE / "inventory.json").write_text(
        json.dumps(
            {
                "base": REF,
                "base_tracked_files": len(
                    git("ls-files", "-z").rstrip(b"\0").split(b"\0")
                ),
                "changed_files_including_inventory": len(names),
                "self_excluded_from_hashes": "docs/phase-9/phase-9.02/inventory.json",
                "files": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
