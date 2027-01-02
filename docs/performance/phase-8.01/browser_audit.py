"""Workflow latencies include Playwright actions and a verified visible destination."""

import time
from collections import defaultdict
from urllib.parse import urlsplit

from bench import stats
from journeys import Host
from phase2 import local_browser
from phase705 import button, fixture
from phase711 import launch
from phase712 import center, repair
from playwright.sync_api import expect, sync_playwright
from win_memory import memory

FRAME = "() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
HOOK = """(() => {
 const info=window.audit={commits:0, intervals:new Set()};
 const set=window.setInterval.bind(window), clear=window.clearInterval.bind(window);
 window.setInterval=(...args)=>{const id=set(...args);info.intervals.add(id);return id};
 window.clearInterval=id=>{info.intervals.delete(id);clear(id)};
 window.__REACT_DEVTOOLS_GLOBAL_HOOK__={supportsFiber:true,renderers:new Map(),
 inject(renderer){this.renderers.set(1,renderer);return 1},
 onCommitFiberRoot(){info.commits++}, onCommitFiberUnmount(){},checkDCE(){}};
})()"""


def run(root):
    docs, app, _ = fixture(root)
    (docs / "atlas.md").write_text("River survey marker", encoding="utf8")
    host = Host(None)
    origin = host.start(app)
    samples = defaultdict(list)
    commits = defaultdict(list)
    rss = []
    try:
        store = app.state.history
        ids = []
        for n in (1, 250):
            cid = store.create("Archive " + str(n))
            ids.append(cid)
            with store.tx(True) as db:
                for i in range(n):
                    rid = f"{cid}-{i}"
                    db.execute(
                        "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                        (rid, cid, i),
                    )
                    for role in ("user", "assistant"):
                        store.append(
                            db, rid, {"role": role, "content": f"Survey entry {i}"}
                        )
            store.remember(cid, "River priority", "project")
            store.remember(cid, "Unrelated appointment", "project")
        from nanobot.session.retrieval import refresh

        refresh(store, ["atlas.md"])
        with sync_playwright() as pw, local_browser(pw) as chrome:
            p = chrome.new_page(viewport={"width": 1366, "height": 850})
            p.add_init_script(HOOK)
            p.set_default_timeout(5000)
            p.goto(origin)
            repair(p, app)
            cdp = p.context.new_cdp_session(p)
            cdp.send("Performance.enable")
            browser_cdp = chrome.new_browser_cdp_session()

            def census():
                processes = browser_cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                totals = defaultdict(int)
                for proc in processes:
                    for k, v in memory(proc["id"]).items():
                        totals[k] += v
                return dict(
                    process_count=len(processes),
                    **totals,
                    **cdp.send("Memory.getDOMCounters"),
                    intervals=p.evaluate("audit.intervals.size"),
                )

            rss.append(census())

            def measure(key, fn):
                before = p.evaluate("audit.commits")
                start = time.perf_counter()
                fn()
                p.evaluate(FRAME)
                samples[key].append((time.perf_counter() - start) * 1000)
                commits[key].append(p.evaluate("audit.commits") - before)

            def open_app(name):
                button(p, name).click()
                p.get_by_role("main", name=name, exact=True).wait_for()

            for i in range(6):
                measure("assistant", lambda: open_app("Assistant"))
                select = p.get_by_label("Conversation", exact=True)

                def switch(cid, text, select=select):
                    select.select_option(cid)
                    expect(p.locator(".term-msg--assistant").last).to_contain_text(text)

                measure("short_chat", lambda: switch(ids[0], "entry 0"))
                measure("long_chat_latest", lambda: switch(ids[1], "entry 249"))

                def older():
                    messages = p.locator(".term-msg--assistant")
                    count = messages.count()
                    button(p, "Load older messages").click()
                    expect(messages.nth(count)).to_be_visible()

                measure("long_chat_page", older)
                measure("files", lambda: open_app("Files"))
                p.get_by_label("Search scope").select_option("folder")
                p.get_by_label("Search filenames").fill("")
                row = p.get_by_title("atlas.md", exact=True)

                def preview(row=row):
                    row.press("Enter")
                    expect(p.locator(".fileviewer-code")).to_contain_text(
                        "River survey"
                    )

                measure("file_preview", preview)
                button(p, "Back").click()

                def search():
                    p.get_by_label("Search scope").select_option("content")
                    p.get_by_label("Search indexed content").fill("River survey")
                    expect(p.locator(".dir-entry")).to_contain_text("River survey marker")

                measure("indexed_search", search)
                measure("memory", lambda: open_app("Memory"))

                def lookup():
                    p.get_by_label("Search memory").fill("River")
                    expect(p.locator(".memory-list li")).to_have_count(1)
                    expect(p.locator(".memory-list li")).to_contain_text("River priority")

                measure("memory_lookup", lookup)
                for view in ("Tasks", "Approvals", "Settings"):
                    measure(view, lambda view=view: open_app(view))
                button(p, "Appearance").click()
                measure(
                    "theme",
                    lambda i=i: p.locator(".appearance select").select_option(
                        "dark" if i % 2 == 0 else "light"
                    ),
                )
                measure("palette", lambda: launch(p))
                p.keyboard.press("Escape")
                measure("notice_center", lambda: center(p))
                p.keyboard.press("Escape")
                open_app("Desktop")
                button(p, "Open Settings window").click()
                win = p.get_by_role("region", name="Settings", exact=True)

                def drag(selector, win=win):
                    box = win.locator(selector).bounding_box()
                    x = box["x"] + min(20, box["width"] / 2)
                    y = box["y"] + box["height"] / 2
                    p.mouse.move(x, y)
                    p.mouse.down()
                    p.mouse.move(x + 14, y + 10, steps=8)
                    p.mouse.up()

                measure("move", lambda: drag(".win-titlebar"))
                measure("resize", lambda: drag(".win-resize-handle"))
                button(win, "Close").click()
                if i in (1, 5):
                    rss.append(census())
            open_app("Assistant")
            hits = []
            p.on(
                "response",
                lambda r: (
                    hits.append(time.perf_counter())
                    if urlsplit(r.url).path == "/health"
                    else None
                ),
            )
            monitor = p.get_by_title("Notification Center", exact=True)
            delivery = []
            for offset in (0, 5, 11, 11, 5, 0):
                with p.expect_response(
                    lambda r: urlsplit(r.url).path == "/health", timeout=20000
                ):
                    pass
                p.wait_for_timeout(offset * 1000)
                prior = monitor.get_attribute("aria-label")
                rid = store.begin(ids[0], "Notice probe")
                store.finish(rid, "completed")
                start = time.perf_counter()
                expect(monitor).not_to_have_attribute(
                    "aria-label", prior, timeout=21000
                )
                delivery.append(
                    {
                        "offset_s": offset,
                        "observed_ms": (time.perf_counter() - start) * 1000,
                    }
                )
            before = len(hits)
            # Controlled hidden-state input to the existing visibility handler.
            p.evaluate(
                "Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))"
            )
            p.wait_for_timeout(16500)
            hidden = len(hits) - before
            with p.expect_response(lambda r: urlsplit(r.url).path == "/health"):
                p.evaluate(
                    "delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))"
                )
            return {
                "workflow_ms": {k: stats(v) for k, v in samples.items()},
                "react_root_commits": dict(commits),
                "browser_process_totals": rss,
                "notification_samples": delivery,
                "notification_ms": stats([r["observed_ms"] for r in delivery]),
                "controlled_hidden_health_reads_16_5s": hidden,
                "conditions": "Six passes incl first use; workflow action through two animation frames. RSS sums can double-count shared pages. Root commits include asynchronous updates.",
            }
    finally:
        host.stop()
