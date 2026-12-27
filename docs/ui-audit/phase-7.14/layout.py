"""Replay the Phase 7.13 matrix on current assets without overwriting that phase's evidence."""

import importlib.util
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
source = here.parent / "phase-7.13/verify.py"
spec = importlib.util.spec_from_file_location("responsive_audit", source)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
audit.HERE = here / "layout"
audit.HERE.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="p714-layout-") as tmp:
    root = Path(tmp)
    audit.isolate(root, allow_children=True)
    audit.run(root, False)
