"""Run the installed desktop suites, retaining only aggregate results in this phase."""

import argparse
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from replay import save


def auxiliary(group):
    from bench import isolate

    with tempfile.TemporaryDirectory(prefix="p803-check-") as tmp:
        folder = Path(tmp)
        isolate(folder / "profile", True)
        if group == "layout":
            audit = runpy.run_path(str(ROOT / "docs/ui-audit/phase-7.13/verify.py"))[
                "run"
            ]
            audit.__globals__["HERE"] = folder
            audit(folder, False)
            report = json.loads((folder / "after.json").read_text(encoding="utf8"))
            save(
                "layout.json",
                {
                    "applications": len(report["matrix"]),
                    "viewports": len(next(iter(report["matrix"].values()))),
                    "layout_checks": sum(map(len, report["matrix"].values())),
                    "axe_states": len(report["axe"]),
                    "violations": sum(
                        len(v["violations"]) for v in report["axe"].values()
                    ),
                    "metrics": report["metrics"],
                },
            )
        elif group.startswith("handover-"):
            import session_handover

            mode = group.removeprefix("handover-")
            session_handover.HERE = folder
            sys.argv = ["session_handover.py", mode]
            session_handover.main()
            report = json.loads(
                (folder / (mode + "-handover.json")).read_text(encoding="utf8")
            )
            save(group + ".json", {"checks": sorted(report), "passed": len(report)})
        else:
            import journeys

            journeys.HERE = folder
            sys.argv = ["journeys.py", group]
            journeys.main()
            report = json.loads(
                (folder / (group + "-journeys.json")).read_text(encoding="utf8")
            )
            save(
                "journeys-" + group + ".json",
                {k: v["assertions_passed"] for k, v in report.items()},
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "group",
        choices=(
            "final",
            "static",
            "layout",
            "production",
            "development",
            "shell",
            "handover-production",
            "handover-development",
        ),
    )
    group = parser.parse_args().group
    if group in ("layout", "development", "production") or group.startswith(
        "handover-"
    ):
        auxiliary(group)
        return 0
    previous = runpy.run_path(str(HERE.with_name("phase-8.02") / "regression.py"))
    run, py, ruff = (previous[k] for k in ("run", "PY", "RUFF"))
    records = {}
    if group == "shell":
        run(
            "shell_workflows",
            [*py, "docs/ui-audit/phase-7.03.1/verify.py", "--workflows-only"],
            ROOT,
            records,
        )
    elif group == "static":
        dist = ROOT / "os_frontend/dist"
        assets = json.loads(
            (HERE / "candidate-bundle.json").read_text(encoding="utf8")
        )["chunks"]
        html = (dist / "index.html").read_text(encoding="utf8")
        matched = all(
            hashlib.sha256((dist / a["file"]).read_bytes()).hexdigest() == a["sha256"]
            for a in assets
        )
        entry = next(a["file"] for a in assets if a["entry"])
        records["shipping_assets"] = {
            "count": len(assets),
            "exit": int(not matched or entry not in html),
        }
        run("compile", [*py, "-m", "compileall", "-q", str(HERE)], ROOT, records)
        run("phase_ruff", [ruff, "check", "--no-cache", str(HERE)], ROOT, records)
        run(
            "critical_ruff",
            [ruff, "check", "--no-cache", "--select", "E9,F63,F7,F82", "."],
            ROOT,
            records,
        )
        capture = subprocess.run(
            [ruff, "check", "--no-cache", "--output-format", "json", "."],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        actual = sorted(
            (
                Path(r["filename"]).relative_to(ROOT).as_posix(),
                r["code"],
                r["location"]["row"],
            )
            for r in json.loads(capture.stdout)
        )
        ledger = ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json"
        expected = sorted(
            (r["file"], r["rule"], r["line"])
            for r in json.loads(ledger.read_text())
            if "Phase 6" in r["origin"]
        )
        records["ruff_ledger"] = {"count": len(actual), "exit": int(expected != actual)}
        run("whitespace", ["git", "diff", "--check"], ROOT, records)
        run(
            "backend_runtime_unchanged",
            ["git", "diff", "--exit-code", "HEAD", "--", "llm-os/nanobot"],
            ROOT,
            records,
        )
    else:
        node = subprocess.check_output(["node", "--version"], text=True).strip()
        assert node.startswith("v24.")
        records["node"] = {"exit": 0, "version": node}
        for directory in ("os_frontend", "llm-os/bridge"):
            run(
                directory + "_build",
                ["npm.cmd", "run", "build"],
                ROOT / directory,
                records,
            )
        for name in ("commands", "windows"):
            run(
                "frontend_unit_" + name,
                ["npm.cmd", "run", "test:" + name],
                ROOT / "os_frontend",
                records,
            )
        for name in (
            "core",
            "assistant",
            "files",
            "memory",
            "tasks",
            "approvals",
            "settings",
            "palette",
            "onboarding",
            "browser",
            "accessibility",
        ):
            run(
                name,
                [*py, str(ROOT / "llm-os/tests/smoke/verify_phase3.py"), name],
                ROOT,
                records,
            )
            save("checks-final.json", records)
        run(
            "windows_desktop_zoom",
            [*py, "docs/ui-audit/phase-7.04/verify.py", "--workflows-only"],
            ROOT,
            records,
        )
        for check in ("layout", "production", "development"):
            run(check, [*py, __file__, check], ROOT, records)
    save("checks-" + group + ".json", records)
    return int(any(row["exit"] for row in records.values()))


if __name__ == "__main__":
    raise SystemExit(main())
