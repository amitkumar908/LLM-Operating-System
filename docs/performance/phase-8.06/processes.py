"""Separate backend counters from the browser driver via a private stdio control pipe."""

import asyncio
import ctypes
import json
import sqlite3
import subprocess
import sys
import threading
import time
import tracemalloc
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE),
    str(HERE.with_name("phase-8.04")),
    str(HERE.with_name("phase-8.03")),
]
from fixture import ROOT, private, save

# isort: split
from phase2 import StaticFiles, local_browser, serve
from phase705 import button, fixture
from phase712 import repair
from playwright.sync_api import sync_playwright
from win_memory import memory
from workflows import seed


def handles():
    count = ctypes.c_ulong()
    assert ctypes.windll.kernel32.GetProcessHandleCount(
        ctypes.c_void_p(-1), ctypes.byref(count)
    )
    return count.value


def send(data):
    print("study " + json.dumps(data), flush=True)


def backend(root, mixed_run):
    docs, app, _ = fixture(root)
    (docs / "survey.txt").write_text("Survey fixture", encoding="utf8")
    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    connect = sqlite3.connect
    counts = {"opened": 0, "closed": 0}

    class Connection(sqlite3.Connection):
        def close(self):
            super().close()
            counts["closed"] += 1

    def observed(*args, **kwargs):
        conn = connect(*args, **kwargs, factory=Connection)
        counts["opened"] += 1
        return conn

    loop = None

    @app.middleware("http")
    async def capture(request, call_next):
        nonlocal loop
        loop = asyncio.get_running_loop()
        return await call_next(request)

    async def tasks():
        return len(asyncio.all_tasks()) - 1

    def census():
        return {
            "memory": memory(),
            "handles": handles(),
            "threads": threading.active_count(),
            "cpu_s": time.process_time(),
            "jobs": len(app.state.runs.jobs),
            "active_transactions": app.state.history.active_transactions,
            "sqlite_connections": counts.copy(),
            "lease": app.state.history.lease is not None,
            "tasks": asyncio.run_coroutine_threadsafe(tasks(), loop).result(5)
            if loop and not loop.is_closed()
            else 0,
            "python_traced_bytes": tracemalloc.get_traced_memory(),
        }

    tracemalloc.start(1)
    with patch.object(sqlite3, "connect", observed), serve(app) as origin:
        send(
            [
                origin,
                app.state.sessions.code,
                seed(app.state.history) if mixed_run else {},
            ]
        )
        for line in sys.stdin:
            if line.strip() == "stop":
                break
            send(census())
    send(census())


def measure(mixed_run):
    proc = subprocess.Popen(
        [sys.executable, "-I", "-X", "utf8", __file__, "server", str(int(mixed_run))],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf8",
    )

    def read():
        while line := proc.stdout.readline():
            if line.startswith("study "):
                return json.loads(line[6:])
        raise RuntimeError("Backend exited before sending a measurement")

    def command(s):
        proc.stdin.write(s + "\n")
        proc.stdin.flush()
        return read()

    try:
        origin, code, ids = read()
        ids = {int(k): v for k, v in ids.items()}
        samples = []
        with ExitStack() as stack:
            pw = stack.enter_context(sync_playwright())
            chrome = stack.enter_context(local_browser(pw))
            p = chrome.new_page(viewport={"width": 1366, "height": 850})
            p.goto(origin)
            repair(
                p,
                SimpleNamespace(
                    state=SimpleNamespace(sessions=SimpleNamespace(code=code))
                ),
            )
            # A confirmed Files-to-Desktop round trip; wait for the page's own DOM.
            script = """async () => {
              const nav=document.querySelector('nav[aria-label="Applications"]');
              const ready=async sel=>{for(let n=0;n<300;n++){
                if(document.querySelector(sel)?.getClientRects().length)return;
                await new Promise(requestAnimationFrame);
              }throw Error('Destination unavailable')};
              nav.querySelector('[aria-label="Files"]').click();await ready('[title="survey.txt"]');
              nav.querySelector('[aria-label="Desktop"]').click();await ready('main[aria-label="Desktop"]');
            }"""
            for i in range(1001):
                if mixed_run and i % 200 == 0:
                    from lifecycle import mixed

                    nav = p.get_by_role("navigation", name="Applications", exact=True)
                    mixed(
                        p,
                        ids,
                        lambda name, nav=nav: button(nav, name).evaluate(
                            "(b)=>b.click()"
                        ),
                    )
                p.evaluate(script)
                if i in (0, 10, 50, 100, 250, 500, 1000):
                    samples.append(
                        {
                            "cycle": i,
                            "backend": command("sample"),
                            "driver_handles": handles(),
                        }
                    )
        shutdown = command("stop")
        assert (
            not shutdown["lease"]
            and not shutdown["active_transactions"]
            and not shutdown["jobs"]
            and not shutdown["tasks"]
        )
        assert (
            shutdown["sqlite_connections"]["opened"]
            == shutdown["sqlite_connections"]["closed"]
        )
        assert proc.wait(timeout=15) == 0
        return {"samples": samples, "shutdown": shutdown}
    finally:
        proc.stdin.close()
        if proc.poll() is None:
            proc.wait(timeout=20)
        proc.stdout.close()


if __name__ == "__main__":
    with private() as root:
        if sys.argv[1:2] == ["server"]:
            backend(root, bool(int(sys.argv[2])))
        else:
            mixed_run = sys.argv[1:] == ["mixed"]
            save(
                HERE
                / ("mixed-processes.json" if mixed_run else "separate-processes.json"),
                measure(mixed_run),
            )
