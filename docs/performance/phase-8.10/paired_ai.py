"""Compare the complete checkpoint and final backend in disjoint interpreters."""

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def capture(repo, root):
    back = repo / "llm-os"
    sys.path[:0] = list(
        map(str, [back, back / "tests", back / "tests/smoke", back / "evals"])
    )
    from verify_phase3 import isolate

    isolate(root / "profile", True)
    import phase2_support
    import profile_v1
    from nanobot.agent import inference

    assert all(
        Path(m.__file__).is_relative_to(back)
        for m in [inference, phase2_support, profile_v1]
    )
    import runner

    sys.path.append(str(HERE.with_name("phase-8.01")))
    import ai_audit

    # Bind the evaluator and its case files to the selected checkout too.
    assert Path(runner.__file__).is_relative_to(back)
    wire = []
    count = 0
    original = inference.request_model

    async def record(provider, request, audit, limits, usage, reserve, deadline, sleep):
        nonlocal count
        raw = json.dumps(
            [request.messages, request.tools],
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        # Replace fixture-generated tool identifiers one-to-one, preserving associations.
        ids = {}
        for msg in request.messages:
            for call in msg.get("tool_calls", []) or []:
                identifier = call["id"]
                ids.setdefault(identifier, "@fixture-call-" + str(len(ids)))
        for key, val in ids.items():
            raw = raw.replace(json.dumps(key), json.dumps(val))
        raw = raw.replace(str(root).replace("\\", "\\\\"), "<fixture>")
        wire.append(hashlib.sha256(raw.encode()).hexdigest())
        before = usage.calls
        try:
            return await original(
                provider, request, audit, limits, usage, reserve, deadline, sleep
            )
        finally:
            count += usage.calls - before

    with patch.object(inference, "request_model", record):
        result = ai_audit.run(root)
    return {
        "attempts": count,
        "envelopes": len(wire),
        "hashes": wire,
        "orchestration_ms": result["read_orchestration_ms"],
        "offline": result["frozen"]["timed_outcome_counts"],
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        repo, root, out = map(Path, sys.argv[1:])
        out.write_text(json.dumps(capture(repo, root)), encoding="utf8")
    else:
        with tempfile.TemporaryDirectory(prefix="phase8-wire-") as folder:
            base = Path(folder)
            old = base / "old"
            with zipfile.ZipFile(
                io.BytesIO(
                    subprocess.check_output(
                        [
                            "git",
                            "archive",
                            "--format=zip",
                            "352747780fe7b05505c665f729536e5b795ddc22",
                        ],
                        cwd=ROOT,
                    )
                )
            ) as archive:
                archive.extractall(old)
            reports = {}
            for arm, repo in (("phase7", old), ("phase8", ROOT)):
                root = base / arm
                root.mkdir()
                output = base / (arm + ".json")
                subprocess.run(
                    [sys.executable, "-I", "-X", "utf8", __file__, repo, root, output],
                    check=True,
                )
                reports[arm] = json.loads(output.read_text())
            a, b = [x.pop("hashes") for x in reports.values()]
            reports["identical_model_visible_envelopes"] = sum(
                x == y for x, y in zip(a, b, strict=True)
            )
            reports["compared"] = len(a)
            (HERE / "paired-ai.json").write_text(
                json.dumps(reports, indent=2) + "\n", encoding="utf8"
            )
            assert a == b and len(a) == 317
            assert all(reports[arm]["attempts"] == 335 for arm in ("phase7", "phase8"))
