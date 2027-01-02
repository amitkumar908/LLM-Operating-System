"""Run the existing offline checks serially. Retain counts and identities only."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACK = ROOT / "llm-os"
PY = [sys.executable, "-I", "-X", "utf8"]
RUFF = str(Path(sys.executable).with_name("ruff.exe"))
SMOKE = BACK / "tests/smoke"


def run(name, cmd, cwd, records):
    start = time.perf_counter()
    result = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=600,
        check=False,
        env={
            **os.environ,
            "npm_config_offline": "true",
            "UV_OFFLINE": "1",
            "PIP_NO_INDEX": "1",
        },
    )
    output = result.stdout + result.stderr
    records[name] = {
        "exit": result.returncode,
        "seconds": round(time.perf_counter() - start, 2),
    }
    counts = re.findall(r"(\d+ (?:passed|failed|skipped))", output)
    if counts:
        records[name]["pytest"] = counts[-3:]
    if name == "core":
        records[name]["matrix_skip_reported"] = any(
            "SKIPPED" in line and "matrix" in line.lower()
            for line in output.splitlines()
        )
    if name.startswith("frontend_unit"):
        records[name]["passing_tests"] = re.findall(r"(?:pass|tests)\s+(\d+)", output)[
            -1:
        ]
    print(name, records[name], flush=True)
    if result.returncode:
        print(output[-4500:], file=sys.stderr)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=["candidate", "final", "static"])
    group = parser.parse_args().group
    runtime = "llm-os/nanobot/runtime.py"
    blob = subprocess.check_output(
        ["git", "hash-object", "--path", runtime, runtime], cwd=ROOT, text=True
    ).strip()
    expected = "75d4e09" if group == "candidate" else "99bbc33"
    if not blob.startswith(expected):
        raise RuntimeError(f"The working runtime does not match the {group} check")
    records = {"runtime": {"exit": 0, "blob": blob}}
    if group == "final":
        version = subprocess.check_output(["node", "--version"], text=True).strip()
        if not version.startswith("v24."):
            raise RuntimeError(
                f"Frontend package.json requires Node 24.x. Current PATH selects {version}."
            )
        records["node"] = {"exit": 0, "version": version}
    if group != "static":
        run("core", [*PY, str(SMOKE / "verify_phase3.py"), "core"], ROOT, records)
    if group == "final":
        for directory, name in (
            (ROOT / "os_frontend", "frontend"),
            (BACK / "bridge", "bridge"),
        ):
            run(name + "_build", ["npm.cmd", "run", "build"], directory, records)
        for name in ("commands", "windows"):
            run(
                "frontend_unit_" + name,
                ["npm.cmd", "run", "test:" + name],
                ROOT / "os_frontend",
                records,
            )
        for suite in (
            "permissions",
            "reliability",
            "recovery",
            "browser",
            "tasks",
            "onboarding",
            "settings",
        ):
            run(suite, [*PY, str(SMOKE / "verify_phase3.py"), suite], ROOT, records)
    if group in ("candidate", "final"):
        run("wheel", [*PY, str(HERE / "wheel.py")], ROOT, records)
        run("mcp", [*PY, str(SMOKE / "verify_phase4_install.py"), "mcp"], ROOT, records)
    if group == "static":
        run(
            "compile",
            [
                *PY,
                "-m",
                "compileall",
                "-q",
                "llm-os/nanobot",
                "llm-os/tests",
                "llm-os/evals",
                "docs/performance",
            ],
            ROOT,
            records,
        )
        run(
            "scoped_ruff",
            [
                RUFF,
                "check",
                "--no-cache",
                str(HERE),
                runtime,
                "llm-os/tests/test_startup_provider.py",
            ],
            ROOT,
            records,
        )
        run(
            "critical_ruff",
            [RUFF, "check", "--no-cache", "--select", "E9,F63,F7,F82", "."],
            ROOT,
            records,
        )
        result = subprocess.run(
            [RUFF, "check", "--no-cache", "--output-format", "json", "."],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        findings = sorted(
            (
                Path(r["filename"]).relative_to(ROOT).as_posix(),
                r["code"],
                r["location"]["row"],
            )
            for r in json.loads(result.stdout)
        )
        ledger = ROOT / "docs/ui-audit/phase-7-review/lint-baseline.json"
        previous = sorted(
            (r["file"], r["rule"], r["line"])
            for r in json.loads(ledger.read_text())
            if "Phase 6" in r["origin"]
        )
        records["inherited_ruff"] = {
            "count": len(findings),
            "matches_ledger": findings == previous,
            "exit": int(findings != previous),
        }
        run("whitespace", ["git", "diff", "--check"], ROOT, records)
    (HERE / f"checks-{group}.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf8"
    )
    return int(any(r["exit"] for r in records.values()))


if __name__ == "__main__":
    raise SystemExit(main())
