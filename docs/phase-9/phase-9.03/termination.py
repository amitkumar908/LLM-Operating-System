"""Kill the writer at a named transaction boundary and inspect in two fresh processes."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from feasibility import inspect, transact

BEFORE = b"B" * 11000
AFTER = b"A" * 32768


def run():
    results = {}
    with tempfile.TemporaryDirectory(prefix="p903-death-") as folder:
        path = Path(folder) / "note.md"
        for boundary in ("validated", "written", "before_commit", "after_commit"):
            path.write_bytes(BEFORE)
            command = [sys.executable, "-I", __file__]
            worker = subprocess.run(
                [*command, str(path), boundary], check=False, timeout=15
            )
            assert worker.returncode == 73
            reads = [
                subprocess.check_output(
                    [*command, str(path), "inspect"], text=True
                ).strip()
                for _ in range(2)
            ]
            assert reads == ["original" if boundary == "after_commit" else "edited"] * 2
            results[boundary] = {"exit": worker.returncode, "fresh_reads": reads}
    (HERE / "termination.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif sys.argv[2] == "inspect":
        print({BEFORE: "edited", AFTER: "original"}[Path(sys.argv[1]).read_bytes()])
    else:
        p = Path(sys.argv[1])

        def boundary(name):
            if name == sys.argv[2]:
                os._exit(73)

        transact(p, inspect(p), AFTER, boundary)
