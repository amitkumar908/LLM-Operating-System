"""Run the original retained-product verifier and write receipts only to P09.03."""

import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    run = runpy.run_path(str(HERE.with_name("phase-9.02") / "regression.py"))["run"]
    run.__globals__["HERE"] = HERE
    run()
