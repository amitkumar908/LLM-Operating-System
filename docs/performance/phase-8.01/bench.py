"""Offline Phase 8.01 benchmark entry point. Run each group in a fresh Python process."""

import argparse
import asyncio
import json
import math
import re
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BACK = ROOT / "llm-os"
sys.path[:0] = list(
    map(
        str,
        (
            HERE,
            BACK,
            BACK / "tests/smoke",
            BACK / "tests",
            BACK / "evals",
            ROOT / "docs/ui-audit/phase-7.14",
            ROOT / "docs/ui-audit/phase-7-review",
        ),
    )
)
from verify_phase3 import isolate


def stats(values):
    v = sorted(values)
    return {
        "n": len(v),
        "median": round(statistics.median(v), 3),
        "p95": round(v[math.ceil(0.95 * len(v)) - 1], 3),
        "min": round(v[0], 3),
        "max": round(v[-1], 3),
    }


def timed(fn):
    start = time.perf_counter()
    value = fn()
    return (time.perf_counter() - start) * 1000, value


def run(group, root, output):
    if group == "stability":
        from stability import run as exercise

        data = exercise(root, cycles=100)
        data["idle_requests"] = [
            re.sub("[0-9a-f]{32}", "<id>", s) for s in data["idle_requests"]
        ]
        return data
    if group == "pages":
        from profile import pages

        return pages(root)
    if group == "execution":
        from phase6 import measure

        return asyncio.run(measure(root))
    if group == "capacity":
        from p6_review.review import workload

        return asyncio.run(workload(root))
    if group == "storage":
        from storage_audit import run as storage

        return storage(root)
    if group == "browser":
        from browser_audit import run as browser

        return browser(root)
    if group == "startup":
        from startup_audit import run as startup

        return startup(root, output)
    if group == "transport":
        from transport_audit import run as transport

        return transport(root)
    if group == "render":
        from render_audit import run as render

        return render(root)
    if group == "ai":
        from ai_audit import run as ai

        return ai(root)
    if group == "imports":
        from import_audit import run as imports

        return imports(root)
    if group == "backend":
        from backend_audit import run as backend

        return backend(root)
    raise ValueError(group)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "group",
        choices=[
            "stability",
            "pages",
            "execution",
            "storage",
            "browser",
            "startup",
            "backend",
            "ai",
            "render",
            "transport",
            "imports",
            "capacity",
        ],
    )
    p.add_argument(
        "--repeat", action="store_true", help="Keep a separate comparison receipt"
    )
    args = p.parse_args()
    group = args.group

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(ROOT), *args], text=True
        ).strip()

    meta = {
        "utc": datetime.now(UTC).isoformat(),
        "revision": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "working_tree": {
            "status_entries": len(git("status", "--porcelain").splitlines()),
            "tracked_product_changes": len(
                git(
                    "diff",
                    "HEAD",
                    "--name-only",
                    "--",
                    "os_frontend/src",
                    "llm-os/nanobot",
                    "llm-os/bridge/src",
                ).splitlines()
            ),
        },
        "group": group,
        "environment": json.loads(
            (HERE / "environment.json").read_text(encoding="utf-8-sig")
        ),
    }
    output = HERE / "repeat" if args.repeat else HERE
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p801-") as tmp:
        root = Path(tmp)
        isolate(root / "profile", True)
        data = run(group, root, output)
    report = output / (group + ".json")
    report.write_text(
        json.dumps({"metadata": meta, "measurements": data}, indent=2) + "\n",
        encoding="utf8",
    )
    print("Saved", report.name)
