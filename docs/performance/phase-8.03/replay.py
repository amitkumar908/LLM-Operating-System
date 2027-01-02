"""Replay unchanged Phase 8.01 fixtures, writing exclusively to the 8.03 ledger."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.with_name("phase-8.01")))
from bench import isolate, run


def save(name, data):
    (HERE / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("baseline", "candidate"))
    parser.add_argument(
        "groups", nargs="+", choices=("startup", "stability", "render", "browser")
    )
    args = parser.parse_args()
    if len(args.groups) > 1:
        for group in args.groups:
            subprocess.run(
                [sys.executable, "-I", "-X", "utf8", __file__, args.arm, group],
                check=True,
            )
        raise SystemExit(0)
    for group in args.groups:
        with tempfile.TemporaryDirectory(prefix="p803-replay-") as tmp:
            root = Path(tmp)
            isolate(root / "profile", True)
            if group in ("browser", "startup", "stability"):
                import journeys
                import stability

                static = root / "frontend"
                shutil.copytree(ROOT / ".dist/phase-8.03" / args.arm, static / "dist")
                journeys.FRONT = stability.FRONT = static
            result = run(group, root, root)
            save(f"{args.arm}-{group}.json", result)
            if group == "startup":
                save(
                    f"{args.arm}-startup-trace.json",
                    json.loads((root / "startup-trace.json").read_text()),
                )
            print("Saved", args.arm, group, flush=True)
            # isolate directs Python temp files into this fixture's disposable profile.
            tempfile.tempdir = str(root.parent)
