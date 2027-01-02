"""Replay the prior matched-screen 1,000-cycle trace without changing its receipts."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save

if __name__ == "__main__":
    study = runpy.run_path(str(HERE.with_name("phase-8.06") / "lifecycle.py"))["study"]
    study.__globals__["save"] = lambda path, data: save(HERE / path.name, data)
    with private() as root:
        save(HERE / "heap.json", study(root, "profiled"))
