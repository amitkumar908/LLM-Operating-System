"""Check original evidence integrity and resolve the historical ledgers' local citations."""

import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
manifest = json.loads((HERE / "intake.json").read_text(encoding="utf-8-sig"))
intake = {r["path"]: r["sha256"] for r in manifest["files"]}
docs = [
    "PROJECT_MASTER_PLAN.md",
    "PHASE8_PERFORMANCE_MASTER_PLAN.md",
    "PERFORMANCE_BASELINE.md",
    "PHASE8_BACKEND_DATABASE_RESOURCE_REPORT.md",
    "PHASE8_AI_RETRIEVAL_NOTIFICATION_REPORT.md",
    "SYSTEM_ARCHITECTURE.md",
    "DATABASE_DESIGN.md",
    "EXECUTION_ARCHITECTURE.md",
    "MEMORY_ARCHITECTURE.md",
    "AI_EVALUATION.md",
    "LIVE_MODEL_EVALUATION.md",
    "RETRIEVAL_EVALUATION.md",
    "RELIABILITY_EVALUATION.md",
    "API_REFERENCE.md",
    "PHASE7_INDEPENDENT_REVIEW.md",
    "PHASE7_COMPLETION_REPORT.md",
    "ACCESSIBILITY.md",
    "llm-os/SECURITY.md",
]
report = {
    "reference_documents": {},
    "historical_phases": {},
    "changed_historical_files": [],
    "invalid_report_links": [],
}
for name in docs:
    data = (ROOT / name).read_text(encoding="utf-8-sig")
    report["reference_documents"][name] = {
        "intake_sha256": intake[name],
        "sections": len(re.findall("^#{1,4} ", data, re.MULTILINE)),
    }
for n in range(1, 10):
    folder = HERE.with_name(f"phase-8.{n:02}")
    counts = {
        "json_receipts": 0,
        "python_benchmarks": 0,
        "markdown_documents": 0,
        "original_files": 0,
    }
    for name, expected in intake.items():
        path = ROOT / name
        if not path.is_relative_to(folder):
            continue
        counts["original_files"] += 1
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            report["changed_historical_files"].append(name)
        if path.suffix == ".json":
            json.loads(data.decode("utf-8-sig"))
            counts["json_receipts"] += 1
        elif path.suffix == ".py":
            ast.parse(data.decode("utf-8-sig"))
            counts["python_benchmarks"] += 1
        elif path.suffix == ".md":
            counts["markdown_documents"] += 1
            for target in re.findall(r"\]\(([^)]+)\)", data.decode("utf-8-sig")):
                if "://" in target or target.startswith("#"):
                    continue
                filename = unquote(target.split("#")[0])
                if not (path.parent / filename).exists():
                    report["invalid_report_links"].append([name, target])
    report["historical_phases"][folder.name] = counts
dependencies = subprocess.check_output(
    [
        "git",
        "diff",
        "--name-only",
        "HEAD",
        "--",
        "os_frontend/package*.json",
        "llm-os/bridge/package*.json",
        "llm-os/pyproject.toml",
        "llm-os/requirements-windows-py312.lock",
    ],
    cwd=ROOT,
    text=True,
)
report["dependency_file_changes"] = dependencies.splitlines()
(HERE / "evidence-review.json").write_text(
    json.dumps(report, indent=2) + "\n", encoding="utf8"
)
assert set(report["changed_historical_files"]) == {
    "docs/performance/phase-8.04/checks.py",
    "docs/performance/phase-8.06/lifecycle.py",
}
assert not report["invalid_report_links"] and not dependencies
