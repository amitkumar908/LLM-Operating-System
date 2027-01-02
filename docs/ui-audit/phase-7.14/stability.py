"""Bounded production Chrome workload. Measure the backend runner separately from the renderer."""

import gzip
import json
import math
import re
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FRONT = ROOT / "os_frontend"
sys.path.insert(0, str(ROOT / "llm-os"))
sys.path.insert(0, str(ROOT / "llm-os/evals"))
sys.path.insert(0, str(ROOT / "llm-os/tests/smoke"))
from verify_phase3 import isolate


def distribution(values):
    return {
        "n": len(values),
        "median": round(statistics.median(values), 2),
        "p95": round(sorted(values)[math.ceil(0.95 * len(values)) - 1], 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
    }


def run(root, cycles=50):
    from phase2 import StaticFiles, local_browser, new_chat, serve
    from phase6 import working_set
    from phase705 import button, fixture
    from phase706 import actions, files, index
    from phase712 import center, repair
    from playwright.sync_api import expect, sync_playwright

    if cycles < 25:
        raise ValueError("Use at least 25 cycles to compare listener retention")
    docs, app, _ = fixture(root)
    (docs / "plan.md").write_text("The Atlas audit deadline is Friday.", encoding="utf8")
    app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
    result = {}
    cold = []
    loads = []
    with serve(app) as origin, sync_playwright() as pw:
        for _ in range(20):
            with local_browser(pw) as chrome:
                p = chrome.new_page()
                p.goto(origin)
                p.get_by_label("Pairing code").wait_for()
                p.wait_for_function("performance.getEntriesByName('first-contentful-paint').length")
                cold.append(
                    p.evaluate(
                        "performance.getEntriesByName('first-contentful-paint')[0].startTime"
                    )
                )
                loads.append(
                    p.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd")
                )
        result.update(
            cold_fcp_ms=distribution(cold), cold_fcp_samples=cold, cold_load_ms=distribution(loads)
        )
        with local_browser(pw) as chrome, chrome.new_context(service_workers="block") as ctx:
            errors = []
            external = []

            def local(route):
                from urllib.parse import urlsplit

                if urlsplit(route.request.url).netloc == urlsplit(origin).netloc:
                    route.continue_()
                else:
                    external.append(route.request.resource_type)
                    route.abort()

            ctx.route("**/*", local)
            p = ctx.new_page()
            p.set_default_timeout(6000)
            p.on("pageerror", lambda err: errors.append(str(err)))
            p.goto(origin)
            repair(p, app)
            new_chat(p, "Stability")
            cdp = ctx.new_cdp_session(p)
            cdp.send("Performance.enable")

            def metric():
                return {
                    m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]
                }

            def census():
                cdp.send("HeapProfiler.collectGarbage")
                return dict(
                    heap_bytes=cdp.send("Runtime.getHeapUsage")["usedSize"],
                    **cdp.send("Memory.getDOMCounters"),
                    runner_rss_bytes=working_set(),
                    jobs=len(app.state.runs.jobs),
                    transactions=app.state.history.active_transactions,
                )

            button(p, "Desktop").click()

            def window_cycle():
                button(p, "Open Settings window").click()
                win = p.get_by_role("region", name="Settings", exact=True)
                expect(win.get_by_role("navigation", name="Settings sections")).to_be_visible()
                button(win, "Close").click()
                expect(win).to_have_count(0)

            # Warm both routes before measuring repeated selection.
            window_cycle()
            files(p)
            button(p, "Desktop").click()
            select_ms = []
            app_ready = []
            samples = {}
            for n in range(1, cycles + 1):
                elapsed = p.evaluate("""async()=>{const b=document.querySelector('nav[aria-label="Applications"] button[aria-label="Files"]');
                    const at=performance.now();b.click();await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                    return performance.now()-at}""")
                start = time.perf_counter()
                expect(p.get_by_title("plan.md", exact=True)).to_be_visible()
                select_ms.append(elapsed)
                app_ready.append(elapsed + 1000 * (time.perf_counter() - start))
                button(p, "Desktop").click()
                window_cycle()
                if n in (1, 10, 25, 50, cycles):
                    samples[n] = census()
            assert samples[cycles]["jsEventListeners"] <= samples[25]["jsEventListeners"] + 5
            result.update(
                navigation_cycles=cycles,
                window_cycles=cycles,
                samples=samples,
                select_to_paint_ms=distribution(select_ms),
                warm_app_ready_ms=distribution(app_ready),
            )
            for n in range(5):
                view = files(p)
                view.get_by_label("Search scope").select_option("folder")
                view.get_by_label("Search filenames").fill("")
                index(view, "plan.md")
                view.get_by_label("Search scope").select_option("content")
                view.get_by_label("Search indexed content").fill("Atlas audit")
                expect(view.locator(".dir-entry")).to_have_count(1)
                button(actions(view, "plan.md"), "Remove from index").click()
                button(view, "Confirm index removal").click()
                view.get_by_label("Search scope").select_option("folder")
                button(p, "Memory").click()
                button(p, "Add memory").click()
                body = p.get_by_label("Memory content")
                body.fill("Atlas initial " + str(n))
                button(p, "Save memory").click()
                button(p, "Edit memory").click()
                body.fill("Atlas corrected " + str(n))
                button(p, "Save memory").click()
                expect(p.get_by_role("region", name="Memory details")).to_contain_text("Revision 2")
                button(p, "Forget memory").click()
                button(p, "Confirm forget memory").click()
                expect(p.get_by_text("No saved memories in this conversation.")).to_be_visible()
                dlg = center(p)
                expect(dlg.locator("li")).not_to_have_count(0)
                button(dlg.locator("li").first, "Dismiss").click()
                p.keyboard.press("Escape")
            button(p, "Assistant").click()
            requests = []
            p.on("request", lambda req: requests.append(req.url.split("?")[0].removeprefix(origin)))
            start = metric()["TaskDuration"]
            cpu = time.process_time()
            p.wait_for_timeout(60000)
            result.update(
                idle_renderer_cpu_s=round(metric()["TaskDuration"] - start, 3),
                idle_runner_cpu_s=round(time.process_time() - cpu, 3),
                idle_seconds=60,
                idle_requests=list(requests),
                after_idle=census(),
                document_memory_notice_cycles=5,
            )
            assert not errors and not external, (errors, external)
            assert not app.state.runs.jobs and not app.state.history.active_transactions
            assert result["idle_renderer_cpu_s"] < 0.6
    assert app.state.history.lease is None
    result["after_shutdown"] = {
        "history_lease": False,
        "pending": len(app.state.pending),
        "jobs": len(app.state.runs.jobs),
    }
    html = (FRONT / "dist/index.html").read_text(encoding="utf8")
    result["entry_gzip_bytes"] = {
        n: len(gzip.compress((FRONT / "dist" / n.lstrip("/")).read_bytes(), mtime=0))
        for n in re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)
    }
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="p714-stability-") as tmp:
        root = Path(tmp)
        isolate(root / "profile", True)
        output = run(root)
    (HERE / "stability.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf8")
    print(json.dumps(output))
