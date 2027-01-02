"""Record comparable host capacity and tool versions without machine or account identifiers."""

import ctypes
import importlib.metadata as meta
import json
import os
import platform
import sqlite3
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Status(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong)
        for n in (
            "physical",
            "available",
            "page",
            "free_page",
            "virtual",
            "free_virtual",
            "extended",
        )
    ]


state = Status()
state.size = ctypes.sizeof(state)
assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state))
summary = {
    "utc": datetime.now(UTC).isoformat(),
    "os": platform.platform(),
    "logical_cpus": os.cpu_count(),
    "processor": platform.processor(),
    "visible_ram": state.physical,
    "available_at_sample": state.available,
    "memory_load_percent": state.load,
    "python": sys.version.split()[0],
    "sqlite": sqlite3.sqlite_version,
    "node": subprocess.check_output(["node", "--version"], text=True).strip(),
    "packages": {
        k: meta.version(k)
        for k in ("playwright", "fastapi", "pytest", "uvicorn", "ruff")
    },
}


def cpu_times():
    values = [ctypes.c_ulonglong() for _ in range(3)]
    assert ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(v) for v in values))
    return [v.value for v in values]


start = cpu_times()
time.sleep(1)
idle, kernel, user = [b - a for a, b in zip(start, cpu_times(), strict=True)]
summary["host_cpu_idle_percent_one_second"] = round(100 * idle / (kernel + user), 2)
output = "environment-later.json" if sys.argv[1:] == ["later"] else "environment.json"
(HERE / output).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
