"""Measure matched production screens over 1,000 navigation cycles in a private browser."""

import asyncio
import ctypes
import gc
import sys
import threading
import time
import tracemalloc
from collections import Counter
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.with_name("phase-8.04")), str(HERE.with_name("phase-8.03"))]
from fixture import ROOT, private, save

# isort: split
import uvicorn
from browser_audit import FRAME, HOOK
from phase2 import StaticFiles, local_browser, serve
from phase705 import button, fixture
from phase711 import launch
from phase712 import center, repair
from playwright.sync_api import expect, sync_playwright
from win_memory import memory
from workflows import seed


def mixed(p, ids, go):
    select = p.get_by_label("Conversation", exact=True)
    msgs = p.locator("article.term-msg")
    go("Assistant")
    select.select_option(ids[1000])
    expect(msgs.last).to_contain_text("Archive 1000 entry 499")
    button(p, "Load older messages").click()
    expect(msgs).to_have_count(80)
    select.select_option(ids[50])
    expect(msgs.last).to_contain_text("Archive 50 entry 24")
    go("Files")
    p.get_by_title("survey.txt", exact=True).press("Enter")
    expect(p.locator(".fileviewer-code")).to_contain_text("Survey fixture")
    button(p, "Back").click()
    go("Memory")
    p.get_by_label("Search memory").fill("Survey")
    button(p, "Add memory").click()
    p.get_by_label("Memory content").fill("Survey observation")
    button(p, "Save memory").click()
    button(p, "Edit memory").click()
    p.get_by_label("Memory content").fill("Survey correction")
    button(p, "Save memory").click()
    button(p, "Forget memory").click()
    button(p, "Confirm forget memory").click()
    go("Tasks")
    expect(button(p, "Refresh tasks")).to_be_visible()
    go("Approvals")
    expect(p.get_by_text("Workspace approvals", exact=True)).to_be_visible()
    launch(p)
    p.keyboard.press("Escape")
    dlg = center(p)
    if dlg.locator("li").count():
        button(dlg.locator("li").first, "Dismiss").click()
    p.keyboard.press("Escape")
    go("Desktop")
    button(p, "Open Settings window").click()
    win = p.get_by_role("region", name="Settings", exact=True)
    expect(button(win, "Appearance")).to_be_visible()
    button(win, "Minimize").click()
    button(p, "Settings (minimized)").click()
    button(win, "Close").click()
    expect(win).to_have_count(0)


def study(root, arm, cycles=1000, output=None, heap_census=None):
    docs, app, _ = fixture(root)
    (docs / "survey.txt").write_text("Survey fixture", encoding="utf8")
    app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
    state = {}
    make = uvicorn.Server

    def observed(config):
        server = make(config)
        state["server"] = server.server_state
        return server

    @app.middleware("http")
    async def capture(request, call_next):
        state["loop"] = asyncio.get_running_loop()
        return await call_next(request)

    checkpoints = []
    if arm != "natural":
        tracemalloc.start(1)
    with (
        patch.object(uvicorn, "Server", observed),
        serve(app) as origin,
        sync_playwright() as pw,
        local_browser(pw) as chrome,
    ):
        store = app.state.history
        ids = seed(store)
        p = chrome.new_page(viewport={"width": 1366, "height": 850})
        p.add_init_script(HOOK)
        p.set_default_timeout(8000)
        faults = []
        requests = Counter()
        p.on("pageerror", lambda _: faults.append(1))
        p.on("request", lambda r: requests.update([r.resource_type]))
        p.goto(origin)
        repair(p, app)
        cdp = p.context.new_cdp_session(p)
        bc = chrome.new_browser_cdp_session()
        cdp.send("Performance.enable")
        nav = p.get_by_role("navigation", name="Applications", exact=True)

        def go(name):
            button(nav, name).evaluate("(b)=>b.click()")

        def screen():
            return {
                "heap_bytes": cdp.send("Runtime.getHeapUsage")["usedSize"],
                **cdp.send("Memory.getDOMCounters"),
                "attached": p.evaluate("document.querySelectorAll('*').length"),
                "intervals": p.evaluate("audit.intervals.size"),
            }

        async def active():
            return len(asyncio.all_tasks()) - 1

        def census(n):
            p.evaluate(FRAME)
            proc = bc.send("SystemInfo.getProcessInfo")["processInfo"]
            sizes = [memory(r["id"]) for r in proc]
            handles = ctypes.c_ulong()
            assert ctypes.windll.kernel32.GetProcessHandleCount(
                ctypes.c_void_p(-1), ctypes.byref(handles)
            )
            sample = {
                "cycle": n,
                "natural": screen(),
                "browser": {k: sum(v[k] for v in sizes) for k in sizes[0]},
                "runner": memory(),
                "cpu_s": time.process_time(),
                "threads": threading.active_count(),
                "handles": handles.value,
                "http_connections": len(state["server"].connections),
                "active_tasks": asyncio.run_coroutine_threadsafe(
                    active(), state["loop"]
                ).result(5),
                "active_transactions": store.active_transactions,
                "jobs": len(app.state.runs.jobs),
                "requests": dict(requests),
                "elapsed_s": time.perf_counter() - start,
                "renderer_task_s": next(
                    x["value"]
                    for x in cdp.send("Performance.getMetrics")["metrics"]
                    if x["name"] == "TaskDuration"
                ),
            }
            if arm != "natural":
                cdp.send("HeapProfiler.collectGarbage")
                sample.update(
                    after_gc=screen(),
                    python_traced_bytes=tracemalloc.get_traced_memory(),
                    python_gc_counts=gc.get_count(),
                )
                if heap_census is not None and n in (1000, 2000):
                    sample["retained_types"] = heap_census(cdp)
                if arm == "control":
                    snapshot = tracemalloc.take_snapshot()
                    by_module = Counter()
                    for line in snapshot.statistics("filename"):
                        path = line.traceback[0].filename.replace("\\", "/")
                        group = next(
                            (
                                x
                                for x in (
                                    "playwright",
                                    "uvicorn",
                                    "nanobot",
                                    "asyncio",
                                    "starlette",
                                    "anyio",
                                )
                                if "/" + x + "/" in path
                            ),
                            "other",
                        )
                        by_module[group] += line.size
                    sample["python_by_module_bytes"] = dict(by_module)
                    sample["performance_entries"] = p.evaluate(
                        "performance.getEntries().length"
                    )
            checkpoints.append(sample)
            save((output or HERE) / (arm + "-progress.json"), checkpoints)

        def cycle():
            if arm == "control":
                p.evaluate("""async () => {
                    const nav = document.querySelector('nav[aria-label="Applications"]');
                    const wait = async selector => {
                      for (let i=0;i<300;i++) {
                        if (document.querySelector(selector)?.getClientRects().length) return;
                        await new Promise(requestAnimationFrame);
                      }
                      throw Error('Expected visible cycle destination');
                    };
                    nav.querySelector('[aria-label="Files"]').click();
                    await wait('[title="survey.txt"]');
                    nav.querySelector('[aria-label="Desktop"]').click();
                    await wait('main[aria-label="Desktop"]');
                }""")
                return
            go("Files")
            expect(p.get_by_title("survey.txt", exact=True)).to_be_visible()
            go("Desktop")
            expect(button(p, "Open Settings window")).to_be_visible()

        mixed(p, ids, go)
        cycle()
        start = time.perf_counter()
        census(0)
        for i in range(1, cycles + 1):
            if i % 200 == 0:
                mixed(p, ids, go)
            cycle()
            if i in (10, 50, 100, 250, 500, 1000, 1500, 2000):
                census(i)
        if arm != "natural":
            cdp.send("DOM.enable")
            detached = cdp.send("DOM.getDetachedDomNodes")["detachedNodes"]
            checkpoints[-1]["detached_roots"] = dict(
                Counter(x["treeNode"]["nodeName"] for x in detached)
            )
            if arm == "control":
                import heap_paths

                checkpoints[-1]["detached_retainer_paths"] = heap_paths.inspect(cdp)
                cdp.send("Runtime.discardConsoleEntries")
                cdp.send("HeapProfiler.collectGarbage")
                checkpoints[-1]["after_console_cleanup"] = screen()
        assert not faults
        p.close()
    drain = {
        "loop_closed": state["loop"].is_closed(),
        "lease": store.lease is not None,
        "transactions": store.active_transactions,
        "connections": len(state["server"].connections),
        "jobs": len(app.state.runs.jobs),
        "pending": len(app.state.pending),
        "browser_connected": chrome.is_connected(),
    }
    assert drain["loop_closed"] and not any(
        v for k, v in drain.items() if k != "loop_closed"
    )
    if arm != "natural":
        tracemalloc.stop()
    return {"checkpoints": checkpoints, "shutdown": drain, "page_errors": len(faults)}


if __name__ == "__main__":
    arm = sys.argv[1]
    assert arm in ("natural", "profiled", "control")
    with private() as root:
        save(HERE / (arm + "-lifecycle.json"), study(root, arm))
