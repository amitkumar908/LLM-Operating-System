"""Profile import fan-out separately to keep instrumentation out of startup comparisons."""

import re
import subprocess
import sys

from bench import HERE, stats


def run(root):
    measured = []
    for i in range(3):
        folder = root / str(i)
        folder.mkdir()
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-X",
                "importtime",
                str(HERE / "backend_child.py"),
                str(folder),
            ],
            capture_output=True,
            check=True,
            timeout=45,
        )
        rows = {}
        for line in proc.stderr.decode(errors="replace").splitlines():
            m = re.fullmatch(r"import time:\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\w.]+)", line)
            if m:
                rows[m[3]] = (int(m[1]) / 1000, int(m[2]) / 1000)
            if m and m[3] == "nanobot.server":
                break
        assert "nanobot.server" in rows
        measured.append(rows)
    common = set.intersection(*(set(r) for r in measured))
    result = {}
    for offset, key in enumerate(("self_ms", "inclusive_ms")):
        summaries = {
            name: stats([r[name][offset] for r in measured]) for name in common
        }
        result[key] = dict(
            sorted(summaries.items(), key=lambda item: -item[1]["median"])[:15]
        )
    return result
