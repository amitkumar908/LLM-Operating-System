"""Run pre-change controls or alternate equal detached source copies in two series."""

import argparse
import compileall
import ctypes
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACK = HERE.parents[2] / "llm-os"
REVISION = "352747780fe7b05505c665f729536e5b795ddc22"
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import stats
from preflight import import_tree, save


def load_snapshot():
    # Record free physical memory and cumulative host CPU counters.
    class Memory(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_ulong),
            ("load", ctypes.c_ulong),
            ("physical", ctypes.c_ulonglong),
            ("available", ctypes.c_ulonglong),
            ("rest", ctypes.c_ulonglong * 5),
        ]

    info = Memory()
    info.length = ctypes.sizeof(info)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        raise ctypes.WinError()
    ticks = [ctypes.c_ulonglong() for _ in range(3)]
    if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in ticks)):
        raise ctypes.WinError()
    return {
        "utc": datetime.now(UTC).isoformat(),
        "available_bytes": info.available,
        "idle_kernel_user_100ns": [x.value for x in ticks],
    }


def observe(source, root, profile=False):
    options = ["-X", "importtime"] if profile else []
    cmd = [
        sys.executable,
        "-I",
        "-X",
        "utf8",
        *options,
        str(HERE / "workflow.py"),
        str(source),
        str(root),
    ]
    start = time.perf_counter()
    with subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf8"
    ) as proc:
        assert proc.stdout.readline().strip() == "started"
        marker = time.perf_counter()
        output, err = proc.communicate(timeout=50)
        if proc.returncode:
            raise RuntimeError(err[-3000:])
    if profile:
        save("workflow-imports.json", import_tree(err))
    row = json.loads(output.strip().splitlines()[-1])
    row["python_launch_ms"] = (marker - start) * 1000
    for key in list(row):
        if key.endswith("_clock"):
            row[key.removesuffix("_clock") + "_ms"] = (row.pop(key) - start) * 1000
    return row


def source_copy(root, arm):
    source = root / arm / "llm-os"
    shutil.copytree(
        BACK / "nanobot",
        source / "nanobot",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    path = "llm-os/nanobot/runtime.py"
    original = subprocess.check_output(
        ["git", "show", f"{REVISION}:{path}"], cwd=BACK.parent
    )
    (source.parent / path).write_bytes(original)
    if arm == "candidate":
        subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(HERE / "candidate.patch")],
            cwd=source.parent,
            check=True,
        )
    assert compileall.compile_dir(source, quiet=2)
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["before", "compare"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="p802-run-") as temp:
        root = Path(temp)
        env = {
            "os": platform.platform(),
            "python": platform.python_version(),
            "packages": {
                n: version(n)
                for n in (
                    "uvicorn",
                    "fastapi",
                    "openai",
                    "httpx",
                    "pydantic",
                    "litellm",
                )
            },
            "revision": REVISION,
        }
        if args.mode == "before":
            observe(BACK, root / "traced", profile=True)
            rows = [observe(BACK, root / str(i)) for i in range(20)]
            save("before.json", {"environment": env, "rows": rows})
            return
        for series in (1, 2):
            folder = root / str(series)
            arms = {arm: source_copy(folder, arm) for arm in ("baseline", "candidate")}
            rows = []
            load = [load_snapshot()]
            for i in range(20):
                order = list(arms) if (i + series) % 2 else list(reversed(arms))
                for arm in order:
                    row = observe(arms[arm], folder / f"{i}-{arm}")
                    rows.append(dict(arm=arm, pair=i, **row))
                if i in (9, 19):
                    load.append(load_snapshot())
            summary = {
                arm: {
                    key: stats([r[key] for r in rows if r["arm"] == arm])
                    for key in row
                    if key != "sdk_at_readiness"
                }
                for arm in arms
            }
            save(
                f"series-{series}.json",
                {"environment": env, "load": load, "rows": rows, "summary": summary},
            )


if __name__ == "__main__":
    main()
