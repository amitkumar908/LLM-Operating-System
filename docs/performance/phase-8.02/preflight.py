"""Reproduce the accepted sampler and retain exclusive/inclusive import trees."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.01")))
from backend_audit import children
from bench import BACK, isolate


def save(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def import_tree(stderr):
    rows = []
    parents = {}
    for line in reversed(stderr.splitlines()):
        m = re.fullmatch(r"import time:\s*(\d+)\s*\|\s*(\d+)\s*\| ( *)([\w.]+)", line)
        if m:
            depth = len(m[3]) // 2
            rows.append([m[4], int(m[1]), int(m[2]), parents.get(depth - 1)])
            parents[depth] = m[4]
    return rows[::-1]


def profile(module, args):
    code = (
        "import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
        "runpy.run_module(sys.argv.pop(1),run_name='__main__')"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-X",
            "importtime",
            "-c",
            code,
            str(BACK),
            module,
            *args,
        ],
        capture_output=True,
        check=True,
        timeout=60,
    )
    return import_tree(result.stderr.decode(errors="replace"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p802-pre-") as temp:
        root = Path(temp)
        isolate(root / "profile", True)
        save(
            "profiles.json",
            {
                mod: profile(mod, ["--help"])
                for mod in ("nanobot.server", "nanobot.cli.commands")
            },
        )
        save("reproduction.json", children(root))
