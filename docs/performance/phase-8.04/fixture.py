"""Shared offline fixture bootstrap and sanitized measurement output."""

import json
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CHECKPOINT = "352747780fe7b05505c665f729536e5b795ddc22"
sys.path.insert(0, str(HERE.with_name("phase-8.01")))
from bench import isolate, stats, timed

__all__ = ["ROOT", "original", "private", "replay", "save", "stats", "timed"]


@contextmanager
def private():
    with tempfile.TemporaryDirectory(prefix="phase8-study-") as tmp:
        root = Path(tmp)
        isolate(root / "profile", True)
        yield root


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


def original(path, name):
    # Trusted project source at the accepted Git revision, loaded only in the fixture.
    import ast
    import importlib

    module = importlib.import_module(path)
    file = Path(module.__file__).relative_to(ROOT).as_posix()
    source = subprocess.check_output(
        ["git", "show", CHECKPOINT + ":" + file], cwd=ROOT
    ).decode("utf8")
    function = next(
        n
        for n in ast.parse(source).body
        if isinstance(n, ast.FunctionDef) and n.name == name
    )
    scope = vars(module).copy()
    exec(compile(ast.Module(body=[function], type_ignores=[]), file, "exec"), scope)  # noqa: S102 - pinned project code in benchmark only
    return scope[name]


@contextmanager
def replay(phase, arm):
    """Select the algorithms in effect at the recorded phase boundary."""
    from contextlib import ExitStack
    from unittest.mock import patch

    with ExitStack() as stack:
        if phase == "8.04" or (phase == "8.05" and arm == "baseline"):
            module = "nanobot.session.memory_manager"
            stack.enter_context(patch(module + ".page", original(module, "page")))
        if phase == "8.04" and arm == "baseline":
            module = "nanobot.api.workspace"
            stack.enter_context(patch(module + ".browse", original(module, "browse")))
        yield


if __name__ == "__main__":
    from bench import run

    phase, group, arm = sys.argv[1:]
    with private() as root, replay(phase, arm):
        save(
            HERE.with_name("phase-" + phase) / (arm + "-" + group + ".json"),
            run(group, root, root),
        )
