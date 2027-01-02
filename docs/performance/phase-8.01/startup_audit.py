"""Interleave new Chrome processes with same-context revisits. Trace allowlisted event names only."""

import json
import time
from collections import defaultdict
from contextlib import ExitStack
from itertools import permutations

from bench import stats
from fastapi.responses import HTMLResponse
from journeys import Host, frontend
from phase2 import local_browser
from phase705 import button, fixture
from playwright.sync_api import sync_playwright

MARKS = """new MutationObserver((_, observer) => {
  if (document.querySelector('main,form')) {
    performance.mark('content-attached'); observer.disconnect();
  }
}).observe(document,{subtree:true, childList:true})"""
READ = """() => {
 const nav=performance.getEntriesByType('navigation')[0];
 const byType=ext=>performance.getEntriesByType('resource').filter(x=>new URL(x.name).pathname.endsWith(ext));
 const fetchMs=ext=>byType(ext).reduce((s,x)=>s+x.duration,0);
 return {html_response_end_ms:nav.responseEnd,load_ms:nav.loadEventEnd,
    dom_attach_ms:performance.getEntriesByName('content-attached')[0].startTime,
    fcp_ms:performance.getEntriesByName('first-contentful-paint')[0].startTime,
    js_resource_sum_ms:fetchMs('.js'),css_resource_sum_ms:fetchMs('.css'),
    transfer_bytes:performance.getEntriesByType('resource').reduce((s,x)=>s+x.transferSize,0),
    foreground:document.visibilityState==='visible', focused:document.hasFocus()};
}"""
TRACE_NAMES = {
    "EvaluateScript",
    "FunctionCall",
    "UpdateLayoutTree",
    "Layout",
    "Paint",
    "ParseHTML",
    "ParseAuthorStyleSheet",
    "firstContentfulPaint",
    "RunMicrotasks",
    "Commit",
}


def capture_trace(cdp, page, origin):
    rows = []

    def collect(data):
        for e in data["value"]:
            if e["name"] in TRACE_NAMES and e.get("ph") in ("X", "R", "I"):
                rows.append(
                    {"name": e["name"], "ts_us": e["ts"], "dur_us": e.get("dur", 0)}
                )

    cdp.on("Tracing.dataCollected", collect)
    cdp.send(
        "Tracing.start",
        {
            "categories": "devtools.timeline,blink.user_timing,loading",
            "transferMode": "ReportEvents",
        },
    )
    page.goto(origin)
    page.wait_for_function(
        "performance.getEntriesByName('first-contentful-paint').length"
    )
    complete = []
    cdp.on("Tracing.tracingComplete", lambda _: complete.append(True))
    cdp.send("Tracing.end")
    deadline = time.monotonic() + 10
    while not complete and time.monotonic() < deadline:
        page.wait_for_timeout(20)
    assert complete and rows
    if rows:
        start = min(e["ts_us"] for e in rows)
        for e in rows:
            e["ts_us"] -= start
    return rows


def run(root, output):
    samples = defaultdict(list)
    trace = {}
    with ExitStack() as stack:
        modes = {}
        for mode in ("production", "development"):
            folder = root / mode
            folder.mkdir()
            _, app, _ = fixture(folder)

            @app.get("/assets/audit-control.html", response_class=HTMLResponse)
            def control():
                return "<main>Local benchmark control</main>"

            host = Host(stack.enter_context(frontend(mode)))
            origin = host.start(app)
            stack.callback(host.stop)
            modes[mode] = (origin, app)
        modes["control"] = (modes["production"][0] + "/assets/audit-control.html", None)
        pw = stack.enter_context(sync_playwright())
        orders = list(permutations(modes))
        for i in range(20):
            for mode in orders[i % len(orders)]:
                origin, app = modes[mode]
                start = time.perf_counter()
                with local_browser(pw) as browser:
                    launch = 1000 * (time.perf_counter() - start)
                    with browser.new_context(service_workers="block") as ctx:
                        page = ctx.new_page()
                        page.set_default_timeout(10000)
                        page.add_init_script(MARKS)
                        for state in ("cold", "warm"):
                            page.bring_to_front()
                            page.goto(origin)
                            entry = (
                                page.get_by_label("Pairing code")
                                if app
                                else page.locator("main")
                            )
                            entry.wait_for()
                            ready = page.evaluate("performance.now()")
                            page.wait_for_function(
                                "performance.getEntriesByName('first-contentful-paint').length"
                            )
                            row = page.evaluate(READ)
                            row.update(
                                launch_ms=launch, control_or_pairing_visible_ms=ready
                            )
                            if app:
                                app.state.sessions.issue_code()
                                entry.fill(app.state.sessions.code)
                                at = time.perf_counter()
                                button(page, "Open workspace").click()
                                page.get_by_text(
                                    "Connected", exact=True
                                ).first.wait_for()
                                row["pair_to_connected_ms"] = 1000 * (
                                    time.perf_counter() - at
                                )
                                at = time.perf_counter()
                                button(page, "Files").click()
                                page.get_by_label("Search scope").wait_for()
                                row["first_files_interaction_ms"] = 1000 * (
                                    time.perf_counter() - at
                                )
                            samples[mode + "_" + state].append(row)
        for mode, (origin, _) in modes.items():
            with local_browser(pw) as browser:
                page = browser.new_page()
                trace[mode] = capture_trace(
                    page.context.new_cdp_session(page), page, origin
                )
    (output / "startup-trace.json").write_text(
        json.dumps(trace, indent=1) + "\n", encoding="utf8"
    )
    return {
        "samples": samples,
        "summary": {
            key: {
                k: stats([r[k] for r in group])
                for k, v in group[0].items()
                if type(v) in (int, float)
            }
            for key, group in samples.items()
        },
        "conditions": "20 fresh OS browser processes per page, followed by one same-page revisit in the same context. OS cache uncontrolled. Separate traces. Launch timing shared within each pair.",
    }
