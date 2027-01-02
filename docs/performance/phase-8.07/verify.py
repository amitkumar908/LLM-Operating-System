"""Run selected installed test suites and write only sanitized pass counts."""

import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
previous = runpy.run_path(str(HERE.with_name("phase-8.02") / "regression.py"))
phase, *suites = sys.argv[1:]
records = {}
for suite in suites:
    previous["run"](
        suite,
        [*previous["PY"], "llm-os/tests/smoke/verify_phase3.py", suite],
        ROOT,
        records,
    )
(HERE.with_name("phase-" + phase) / "targeted.json").write_text(
    json.dumps(records, indent=2) + "\n", encoding="utf8"
)
raise SystemExit(int(any(v["exit"] for v in records.values())))
