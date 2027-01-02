"""Compare small native operations, keeping observations separate from HTTP timings."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-9.01"))]
from baseline import distribution
from feasibility import (
    check,
    error_of,
    inspect,
    observe,
    replace,
    transact,
)

A = b"a" * 8400
B = b"b" * 8400
C = b"newer independent save"


def probe(root):
    p = root / "test.md"
    stage = root / "stage"
    parked = root / "parked"
    result = {}
    p.write_bytes(B)
    with observe(p, 5) as guard:
        subprocess.run(
            [sys.executable, "-I", __file__, str(p), "move-name"], check=True
        )
        assert guard.read() == B and p.read_bytes() == C
        # Stop on divergence. This name no longer denotes the guarded object.
        result["delete_share_read_guard_held"] = {
            "guard_still_edited": True,
            "name_now_editor_file": True,
            "restore_refused": True,
        }
    parked.unlink()
    p.write_bytes(B)
    assert (
        subprocess.run(
            [sys.executable, "-I", __file__, str(p), "partial"], check=False
        ).returncode
        == 73
    )
    assert p.read_bytes() == A[:4200] + B[4200:]
    result["in_place_exit"] = {
        "exit": 73,
        "original_prefix_bytes": 4200,
        "edited_suffix_bytes": 4200,
    }
    p.write_bytes(B)
    assert (
        subprocess.run(
            [sys.executable, "-I", __file__, str(p), "park"], check=False
        ).returncode
        == 73
    )
    assert not p.exists() and parked.read_bytes() == B
    result["park_exit"] = {
        "exit": 73,
        "public_name_missing": True,
        "parked_bytes_exact": True,
    }
    parked.rename(p)
    timings = {}
    for method in (
        "strict_staged_refusal",
        "delete_sharing_ReplaceFileW",
        "guard_released_replace",
        "in_place_flush",
        "park_and_publish",
        "transactional_overwrite",
    ):
        measured = []
        for i in range(21):
            p.write_bytes(B)
            stage.write_bytes(A)
            expected = inspect(p)
            start = time.perf_counter_ns()
            if method == "strict_staged_refusal":
                with observe(p, 1):
                    assert error_of(lambda: stage.replace(p))["winerror"] == 5
            elif method == "delete_sharing_ReplaceFileW":
                with observe(p, 5):
                    check(
                        replace(str(p), str(stage), None, 0, None, None), "ReplaceFileW"
                    )
            elif method == "guard_released_replace":
                with observe(p, 1) as guard:
                    assert guard.read() == B
                stage.replace(p)
            elif method == "in_place_flush":
                with p.open("r+b") as f:
                    f.write(A)
                    f.flush()
                    os.fsync(f.fileno())
            elif method == "park_and_publish":
                p.rename(parked)
                stage.rename(p)
                parked.unlink()
            else:
                transact(p, expected, A)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            assert p.read_bytes() == (B if method == "strict_staged_refusal" else A)
            if i:
                measured.append(elapsed)
            stage.unlink(missing_ok=True)
        timings[method] = distribution(measured)
    result["primitive_ms_8400_bytes"] = timings
    return result


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory(prefix="p903-alternatives-") as tmp:
            result = probe(Path(tmp))
        (HERE / "alternatives.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf8"
        )
    else:
        p = Path(sys.argv[1])
        if sys.argv[2] == "partial":
            with p.open("r+b") as f:
                f.write(A[:4200])
                f.flush()
                os.fsync(f.fileno())
                os._exit(73)
        p.rename(p.with_name("parked"))
        if sys.argv[2] == "park":
            os._exit(73)
        p.write_bytes(C)
