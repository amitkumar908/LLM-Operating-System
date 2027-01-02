"""Serial independent replays on new private data, preserving all original receipts."""

import asyncio
import cProfile  # noqa: F401 -- reserve the standard library profile module
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save


def function(phase, file, name):
    return runpy.run_path(str(HERE.with_name("phase-8." + phase) / file))[name]


def measure(root, group):
    if group == "api":
        return asyncio.run(function("04", "api_study.py", "run")("pairs", root))
    if group == "database":
        return asyncio.run(function("05", "database.py", "run")(root, "pairs"))
    if group == "index":
        return function("08", "index_study.py", "run")(root, "final")
    if group == "reset":
        return function("08", "parity.py", "run")(root)
    if group == "context":
        return function("09", "context_study.py", "study")(root, "final")
    from bench import run

    return run(group, root, root)


if __name__ == "__main__":
    group = sys.argv[1]
    with private() as root:
        save(HERE / (group + ".json"), measure(root, group))
