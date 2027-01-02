"""Run isolated project checks, storing aggregate receipts in the selected phase."""

import json
import runpy
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
old = runpy.run_path(str(HERE.with_name("phase-8.02") / "regression.py"))
run, py = old["run"], old["PY"]
phase, group = sys.argv[1:3]
out = HERE.with_name("phase-" + phase)
records = {}


def check(name, args, cwd=ROOT):
    run(name, args, cwd, records)
    (out / ("checks-" + group + ".json")).write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf8"
    )


def smoke(names):
    for name in names.split():
        script = "verify_phase4_install.py" if name == "mcp" else "verify_phase3.py"
        check(name, [*py, "llm-os/tests/smoke/" + script, name])


if group == "backend":
    smoke("permissions contracts reliability phase6 files")
elif group == "database":
    smoke("phase5 recovery memory")
elif group == "resource":
    smoke("review6 recovery mcp approvals onboarding")
elif group == "mcp":
    smoke("mcp")
elif group == "final":
    for directory in ("os_frontend", "llm-os/bridge"):
        check(directory + "_build", ["npm.cmd", "run", "build"], ROOT / directory)
    for name in ("commands", "windows"):
        check(
            "frontend_unit_" + name,
            ["npm.cmd", "run", "test:" + name],
            ROOT / "os_frontend",
        )
    if phase == "8.10":
        for name, script, *args in (
            ("reference_bundles", "reference_bundles.py"),
            ("entry_bundles", "desktop.py", "bundle"),
            ("full_stack_ai", "paired_ai.py"),
            ("cold_and_warm_interactions", "interaction.py"),
            ("diagnostic_heap", "extra.py", "profiled"),
            ("separate_processes", "extra.py", "processes"),
            ("hidden_and_restored", "visibility.py"),
            ("timed_journeys", "journey_times.py"),
            ("frozen_retrieval", "quality.py"),
        ):
            check(name, [*py, str(out / script), *args])
    smoke(
        "core permissions contracts reliability phase5 phase6 review6 grounding recovery mcp assistant files memory tasks task-checklist approvals settings palette onboarding browser accessibility"
    )
    check("wheel", [*py, "docs/performance/phase-8.02/wheel.py"])
    check("installed_mcp", [*py, "llm-os/tests/smoke/verify_phase4_install.py", "mcp"])
    for suite in ("phase-7.03.1", "phase-7.04"):
        check(suite, [*py, "docs/ui-audit/" + suite + "/verify.py", "--workflows-only"])
    for suite in (
        "layout",
        "production",
        "development",
        "handover-production",
        "handover-development",
        "files-compare",
    ):
        check(suite, [*py, __file__, phase, suite])
elif group == "eval":
    cases = {
        "routing": ["runner.py"],
        **{
            "routing_" + k: ["review_v2.py", "--split", k]
            for k in ("discovery", "confirmation")
        },
        "original_ground": ["p6_review/review.py", "grounding"],
        "workload": ["p6_review/review.py", "workload"],
        **{
            "ground_" + k: ["p61/evaluate.py", k]
            for k in ("confirmation", "regression")
        },
        "final_ground": ["p6_final/verify.py"],
    }
    with tempfile.TemporaryDirectory() as tmp:
        for name, (script, *args) in cases.items():
            output = Path(tmp) / (name + ".json")
            check(
                name,
                [
                    *py,
                    str(ROOT / "llm-os/evals" / script),
                    *args,
                    "--output",
                    str(output),
                ],
            )
            if output.exists():
                data = json.loads(output.read_text(encoding="utf8"))
                expected_key = {
                    "routing": "v1",
                    "routing_discovery": "discovery",
                    "routing_confirmation": "confirmation",
                    "original_ground": "original",
                    "ground_regression": "g60",
                    "ground_confirmation": "g44",
                    "final_ground": "g27",
                }.get(name)
                if expected_key:
                    cases = (
                        data
                        if isinstance(data, list)
                        else data.get("cases", data.get("rows"))
                    )
                    failed = [
                        r["id"] for r in cases if not r.get("passed", r.get("correct"))
                    ]
                    actual = {
                        "total": len(cases),
                        "passed": len(cases) - len(failed),
                        "failed_ids": failed,
                    }
                    expected = json.loads(
                        (
                            ROOT / "docs/ui-audit/phase-7.14/regression-results.json"
                        ).read_text()
                    )["offline"][expected_key]
                    records[name].update(actual)
                    records[name]["exit"] |= int(
                        any(expected[k] != v for k, v in actual.items())
                    )
                    (out / ("checks-" + group + ".json")).write_text(
                        json.dumps(records, indent=2) + "\n", encoding="utf8"
                    )

                # Preserve numeric scores only; case text and fixture IDs stay disposable.
                def scores(obj):
                    if isinstance(obj, dict):
                        return {
                            k: v for k, x in obj.items() if (v := scores(x)) is not None
                        }
                    if isinstance(obj, (float, int, bool)):
                        return obj
                    return None

                (out / ("score-" + name + ".json")).write_text(
                    json.dumps(
                        scores(data) if isinstance(data, dict) else actual, indent=2
                    )
                    + "\n",
                    encoding="utf8",
                )
else:
    prev = HERE.with_name("phase-8.03")
    sys.path.insert(0, str(prev))

    def save(name, data):
        (out / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")

    if group == "files-compare":
        fn = runpy.run_path(str(prev / "files.py"))["main"]
        sys.argv = [str(prev / "files.py"), "compare"]
        fn.__globals__["save"] = save
        fn()
    else:
        fn = runpy.run_path(str(prev / "verify.py"))["auxiliary"]
        fn.__globals__["save"] = save
        fn(group)
raise SystemExit(int(any(row["exit"] for row in records.values())))
