"""Measure commit-to-visible-notice on a paired real browser. Store aggregate observations only."""

import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import ROOT, private, save
from phase2 import StaticFiles, local_browser, new_chat, serve
from phase705 import fixture
from phase712 import repair
from playwright.sync_api import expect, sync_playwright
from win_memory import memory


def study(root, arm):
    _, app, _ = fixture(root)
    assets = ROOT / (
        ".dist/phase-8.03/candidate" if arm == "baseline" else "os_frontend/dist"
    )
    app.mount("/", StaticFiles(directory=assets, html=True))
    rows = []
    with serve(app) as origin, sync_playwright() as pw, local_browser(pw) as chrome:
        p = chrome.new_page()
        calls = Counter()

        def request(r):
            calls[
                "health" if urlsplit(r.url).path == "/health" else r.resource_type
            ] += 1

        p.on("request", request)
        p.goto(origin)
        repair(p, app)
        new_chat(p, "Observed")
        entry = p.get_by_label("Message", exact=True)
        expect(entry).to_be_editable()
        cdp = p.context.new_cdp_session(p)
        cdp.send("Performance.enable")
        browser = chrome.new_browser_cdp_session()

        def resources():
            procs = browser.send("SystemInfo.getProcessInfo")["processInfo"]
            return {
                "runner": memory(),
                "browser_working_bytes": sum(
                    memory(x["id"])["working_set_bytes"] for x in procs
                ),
                "runner_cpu_s": time.process_time(),
                "renderer_task_s": next(
                    x["value"]
                    for x in cdp.send("Performance.getMetrics")["metrics"]
                    if x["name"] == "TaskDuration"
                ),
                "requests": dict(calls),
            }

        start = resources()
        p.wait_for_timeout(16000)
        idle = resources()
        store = app.state.history
        with store.tx() as db:
            cid = db.execute(
                "SELECT id FROM conversation WHERE title='Observed'"
            ).fetchone()[0]
        monitor = p.get_by_title("Notification Center", exact=True)
        for i, (watch, offset) in enumerate(
            ((True, 0), (True, 5), (True, 10), (False, 5))
        ):
            # Start from a real next heartbeat in both builds; excludes study setup and idle drift.
            with p.expect_response(
                lambda r: urlsplit(r.url).path == "/health", timeout=18000
            ):
                pass
            p.wait_for_timeout(offset * 1000)
            old = monitor.get_attribute("aria-label")
            p.evaluate(
                """old=>{window.delivered=0;const el=document.querySelector('[title="Notification Center"]');
              const obs=new MutationObserver(()=>{if(el.getAttribute('aria-label')!==old){window.delivered=Date.now();obs.disconnect()}});
              obs.observe(el,{attributes:true,attributeFilter:['aria-label']})}""",
                old,
            )
            before = dict(calls)
            if watch:
                entry.fill("Offline survey " + str(i))
                entry.press("Enter")
            else:
                rid = store.begin(cid, "Synthetic background task")
                store.finish(rid, "completed")
            expect(monitor).not_to_have_attribute("aria-label", old, timeout=21000)
            with store.tx() as db:
                event = db.execute(
                    "SELECT e.at FROM run_event e JOIN run r ON r.id=e.run WHERE r.conversation=? AND e.kind='completed' ORDER BY e.seq DESC LIMIT 1",
                    (cid,),
                ).fetchone()
            assert event is not None
            latency = p.evaluate("window.delivered") - event[0] * 1000
            assert 0 <= latency < 22000
            rows.append(
                {
                    "watched": watch,
                    "phase_offset_s": offset,
                    "latency_ms": round(latency, 2),
                    "feed_requests": calls["health"] - before.get("health", 0),
                }
            )
        end = resources()
        assert "4 unread" in monitor.get_attribute("aria-label")
        p.evaluate(
            "Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))"
        )
        hits = calls["health"]
        p.wait_for_timeout(16000)
        hidden = calls["health"] - hits
        assert hidden == 0
        with p.expect_response(lambda r: urlsplit(r.url).path == "/health"):
            p.evaluate(
                "delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))"
            )
        expect(monitor).to_have_attribute("aria-label", "Notification Center, 4 unread")
    return {
        "observations": rows,
        "resources": {"start": start, "idle_16s": idle, "end": end},
        "hidden_feed_requests_16s": hidden,
        "deduplicated_after_reconnect": True,
    }


if __name__ == "__main__":
    arm = sys.argv[1]
    assert arm in ("baseline", "candidate")
    with private() as root:
        save(HERE / (arm + ".json"), study(root, arm))
