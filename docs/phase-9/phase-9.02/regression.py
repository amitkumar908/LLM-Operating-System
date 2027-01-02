"""Run the retained application from an isolated source copy with offline prerequisites."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REF = "58e170df75b9c87d566abb72ff125f028fbf6b52"


def run():
    assert (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        == REF
    )
    changed = subprocess.check_output(
        ["git", "diff", "HEAD", "--name-only", "--", "os_frontend", "llm-os"],
        cwd=ROOT,
        text=True,
    ).splitlines()
    assert not [f for f in changed if f != "llm-os/SECURITY.md"]
    new = subprocess.check_output(
        [
            "git",
            "ls-files",
            "--others",
            "--exclude-standard",
            "--",
            "os_frontend",
            "llm-os",
        ],
        cwd=ROOT,
        text=True,
    )
    assert not new
    report = {"retained_revision": REF, "groups": {}}
    env = {
        **os.environ,
        "UV_LINK_MODE": "copy",
        "UV_OFFLINE": "1",
        "PIP_NO_INDEX": "1",
        "npm_config_offline": "true",
    }
    with tempfile.TemporaryDirectory(prefix="p9-regression-") as tmp:
        root = Path(tmp) / "src"
        for rel in (
            subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
            .decode()
            .rstrip("\0")
            .split("\0")
        ):
            target = root / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(ROOT / rel, target)

        def check(name, argv, cwd=root, extra=None):
            start = time.monotonic()
            p = subprocess.run(
                argv,
                cwd=cwd,
                env={**env, **(extra or {})},
                capture_output=True,
                text=True,
                errors="replace",
                timeout=900,
                check=False,
            )
            counts = re.findall(
                r"(?:\d+ (?:passed|skipped|failed)|# (?:tests|pass|fail) \d+)",
                p.stdout + "\n" + p.stderr,
            )
            report["groups"][name] = {
                "exit": p.returncode,
                "seconds": round(time.monotonic() - start, 2),
                "test_counts": counts[-5:],
            }
            print(name, report["groups"][name], flush=True)
            if p.returncode:
                print(p.stdout[-600:], p.stderr[-600:], flush=True)
            (HERE / "regression.json").write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf8"
            )

        py = [sys.executable, "-I", "-X", "utf8"]
        for folder in ("os_frontend", "llm-os/bridge"):
            shutil.copytree(
                ROOT / folder / "node_modules", root / folder / "node_modules"
            )
            check(folder + " build", ["npm.cmd", "run", "build"], root / folder)
        for suite in ("commands", "windows"):
            check(suite, ["npm.cmd", "run", "test:" + suite], root / "os_frontend")
        for suite in [
            "core",
            "permissions",
            "contracts",
            "reliability",
            "phase5",
            "phase6",
            "review6",
            "grounding",
            "recovery",
            "assistant",
            "files",
            "memory",
            "tasks",
            "task-checklist",
            "approvals",
            "settings",
            "palette",
            "onboarding",
            "browser",
            "accessibility",
        ]:
            check(suite, [*py, "llm-os/tests/smoke/verify_phase3.py", suite])
        check("wheel", [*py, "docs/performance/phase-8.02/wheel.py"])
        check("mcp", [*py, "llm-os/tests/smoke/verify_phase4_install.py", "mcp"])
        for group in (
            "layout",
            "production",
            "development",
            "handover-production",
            "handover-development",
            "eval",
        ):
            check(group, [*py, "docs/performance/phase-8.04/checks.py", "8.10", group])
        study = root / "docs/performance/phase-8.10"
        for key, filename in (
            ("reflow", "layout.json"),
            ("journeys_production", "journeys-production.json"),
            ("journeys_development", "journeys-development.json"),
            ("handover_prod", "handover-production.json"),
            ("handover_dev", "handover-development.json"),
            ("frozen", "checks-eval.json"),
        ):
            report[key] = json.loads((study / filename).read_bytes())
        report["reflow"].pop("metrics", None)
        check(
            "canonical_envelopes",
            [*py, str(study / "paired_ai.py")],
            extra={"GIT_DIR": str(ROOT / ".git"), "GIT_WORK_TREE": str(root)},
        )
        capture = json.loads((study / "paired-ai.json").read_bytes())
        assert capture["phase8"]["orchestration_ms"]["p95"] < 150
        shutil.copyfile(study / "paired-ai.json", HERE / "envelopes.json")
        report["model_visible"] = {
            "matching": capture["identical_model_visible_envelopes"],
            "attempts_each": [capture[k]["attempts"] for k in ("phase7", "phase8")],
        }
        check("ranking", [*py, str(study / "quality.py")])
        for name, args in [
            ("notice-order", ["node", str(study / "notice-order.cjs"), "after"]),
            ("approval_reentry", [*py, str(study / "approval_reentry.py"), "after"]),
            ("mixed", [*py, str(study / "mixed_journey.py")]),
            ("visibility", [*py, str(study / "visibility.py")]),
        ]:
            check(name, args)
        check(
            "compile",
            [
                *py,
                "-m",
                "compileall",
                "-q",
                "llm-os/nanobot",
                "llm-os/tests",
                "llm-os/evals",
            ],
        )
        # Verify every freshly emitted production file against the qualified build.
        build = root / "os_frontend/dist"
        outputs = [p for p in build.rglob("*") if p.is_file()]
        measured = ROOT / "os_frontend/dist"

        def digest(p):
            return hashlib.sha256(p.read_bytes()).hexdigest()

        assert all(
            digest(p) == digest(measured / p.relative_to(build)) for p in outputs
        )
        assert len(outputs) == 20
        report["matched_frontend_outputs"] = len(outputs)
    (HERE / "regression.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    assert all(x["exit"] == 0 for x in report["groups"].values())


if __name__ == "__main__":
    run()
