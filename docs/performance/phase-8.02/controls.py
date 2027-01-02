"""Negative control with the verbatim Phase 8.01 injected-provider child in both arms."""

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from experiment import BACK, save, source_copy


def prepare(root, arm):
    source = source_copy(root, arm)
    for path in ("tests/smoke/verify_phase3.py", "tests/phase2_support.py"):
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(BACK / path, source / path)
    audit = source.parent / "docs/performance/phase-8.01"
    audit.mkdir(parents=True)
    for name in ("backend_child.py", "win_memory.py"):
        shutil.copy2(HERE.with_name("phase-8.01") / name, audit / name)
    return audit / "backend_child.py"


def main():
    rows = []
    with tempfile.TemporaryDirectory(prefix="p802-controls-") as temp:
        root = Path(temp)
        arms = {arm: prepare(root, arm) for arm in ("baseline", "candidate")}
        for i in range(20):
            for arm in list(arms) if i % 2 == 0 else list(reversed(arms)):
                work = root / f"{arm}-{i}"
                work.mkdir()
                start = time.perf_counter()
                cmd = [sys.executable, "-I", "-X", "utf8", str(arms[arm]), str(work)]
                with subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
                ) as proc:
                    assert proc.stdout.readline().strip() == "started"
                    marker = time.perf_counter()
                    out, err = proc.communicate(timeout=45)
                    if proc.returncode:
                        raise RuntimeError(err[-2000:])
                row = json.loads(out.strip().splitlines()[-1])
                row["process_to_paired_health_ms"] = (
                    row.pop("health_clock") - start
                ) * 1000
                row["python_launch_ms"] = (marker - start) * 1000
                rows.append(dict(arm=arm, pair=i, **row))
    save("controls.json", rows)


if __name__ == "__main__":
    main()
