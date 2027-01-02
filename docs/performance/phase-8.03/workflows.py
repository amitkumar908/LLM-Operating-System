"""Scale and interaction probes against the real desktop with deterministic synthetic state."""

import argparse
import sys
import tempfile
import time
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import isolate, stats
from browser_audit import FRAME
from journeys import frontend, message
from phase2 import StaticFiles, local_browser, new_chat, serve
from phase705 import button, fixture
from phase706 import actions, index
from phase711 import command, launch
from phase712 import center, repair
from playwright.sync_api import expect, sync_playwright
from render_audit import HOOK
from replay import ROOT, save

NETWORK = """since => performance.getEntriesByType('resource').filter(r=>r.startTime>=since)
.map(r=>{const path=new URL(r.name).pathname;return {
  group:path.startsWith('/assets/')?'asset':path.startsWith('/workspace/')?path.split('/').slice(0,3).join('/'):
    path.startsWith('/library/documents')?'documents':path.includes('/messages')?'messages':'other local',
  duration:r.duration,ttfb:r.responseStart-r.requestStart}})"""


def seed(store):
    ids = {}
    for n in (50, 100, 500, 1000):
        cid = ids[n] = store.create(f"Archive {n}")
        with store.tx(True) as db:
            for i in range(n // 2):
                rid = f"{cid}-{i}"
                db.execute(
                    "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'completed',?)",
                    (rid, cid, i),
                )
                for role in ("user", "assistant"):
                    store.append(
                        db,
                        rid,
                        {
                            "role": role,
                            "content": f"Archive {n} entry {i}. "
                            + "Survey notes. " * 24,
                        },
                    )
    return ids


def exercise(page, app, ids, dev):
    samples = {}
    cdp = page.context.new_cdp_session(page)
    cdp.send("Performance.enable")
    page.evaluate("""() => {performance.setResourceTimingBufferSize(4000);window.longTasks=[];
      new PerformanceObserver(list=>longTasks.push(...list.getEntries().map(r=>[r.startTime,r.duration])))
      .observe({type:'longtask'})}""")

    def counters():
        return {
            r["name"]: r["value"] for r in cdp.send("Performance.getMetrics")["metrics"]
        }

    @contextmanager
    def measure(key):
        if dev:
            page.evaluate("renderSamples.length=0")
        at = page.evaluate("performance.now()")
        before = counters()
        start = time.perf_counter()
        yield
        page.evaluate(FRAME)
        after = counters()
        row = samples[key] = {
            "driver_ms": round((time.perf_counter() - start) * 1000, 2),
            "resources": page.evaluate(NETWORK, at),
            "elements": page.locator("*").count(),
            "cdp_ms": {
                k: round((after[k] - before[k]) * 1000, 3)
                for k in (
                    "ScriptDuration",
                    "LayoutDuration",
                    "RecalcStyleDuration",
                    "TaskDuration",
                )
            },
            "layout_count": after["LayoutCount"] - before["LayoutCount"],
            "long_tasks_ms": page.evaluate(
                "at=>longTasks.filter(r=>r[0]>=at).map(r=>r[1])", at
            ),
        }
        if dev:
            groups = defaultdict(list)
            for name, duration in page.evaluate("renderSamples"):
                groups[name].append(duration)
            row["components"] = {
                name: stats(v)
                for name, v in groups.items()
                if all(t is not None for t in v)
            }

    def nav(name):
        page.get_by_role("navigation", name="Applications", exact=True).get_by_role(
            "button", name=name, exact=True
        ).click()

    select = page.get_by_label("Conversation", exact=True)
    entry = page.get_by_label("Message", exact=True)
    history = page.get_by_role("region", name="Conversation history")
    messages = history.locator("article.term-msg")
    for n, cid in ids.items():
        with measure(f"history-{n}-open"):
            select.select_option(cid)
            expect(messages.last).to_contain_text(f"Archive {n} entry {n // 2 - 1}.")
            expect(messages).to_have_count(40)
        with measure(f"history-{n}-scroll"):
            history.evaluate("el=>el.scrollTo(0,0)")
            expect(button(page, "Load older messages")).to_be_visible()
        with measure(f"history-{n}-older"):
            button(page, "Load older messages").click()
            expect(messages).to_have_count(min(80, n))
        samples[f"history-{n}-older"]["scroll"] = history.evaluate(
            "el=>({top:el.scrollTop,height:el.scrollHeight,viewport:el.clientHeight})"
        )
        with measure(f"history-{n}-typing"):
            expect(entry).to_be_editable()
            entry.press_sequentially("Survey draft")
            expect(entry).to_have_value("Survey draft")
    with measure("return-previous-conversation"):
        select.select_option(ids[500])
        expect(messages.last).to_contain_text("Archive 500 entry 249.")
        expect(entry).to_have_value("Survey draft")
    with measure("new-message"):
        message(page, "Field report")
        expect(history.get_by_role("heading", name="Field report")).to_be_visible()
    for i in (1, 2):
        with measure(f"create-{i}"):
            new_chat(page, f"Study {i}")
            expect(entry).to_be_editable()
        with measure(f"palette-files-{i}"):
            command(page, "Files")
            win = page.get_by_role("region", name="Files", exact=True)
            win.get_by_title("n50", exact=True).wait_for()
        for selector, name, field in (
            (".win-titlebar", "move", "x"),
            (".win-resize-handle", "resize", "width"),
        ):
            with measure(f"{name}-{i}"):
                old = win.bounding_box()
                b = win.locator(selector).bounding_box()
                x, y = b["x"] + min(16, b["width"] / 2), b["y"] + b["height"] / 2
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + 24, y + 10, steps=8)
                page.mouse.up()
                assert win.bounding_box()[field] > old[field]
        for cmd, layout in (("Snap left", "left"), ("Maximize", "maximized")):
            with measure(f"{cmd}-{i}"):
                button(win, cmd).click()
                expect(win).to_have_attribute("data-layout", layout)
        with measure(f"minimize-{i}"):
            button(win, "Minimize").click()
            expect(win).to_be_hidden()
        with measure(f"restore-{i}"):
            button(page, "Files (minimized)").click()
            win.get_by_title("n50", exact=True).wait_for()
        button(win, "Close").click()
        nav("Assistant")
        with measure(f"palette-{i}"):
            launch(page)
        page.keyboard.press("Escape")
        with measure(f"notification-center-{i}"):
            center(page)
        page.keyboard.press("Escape")

    nav("Files")
    view = page.get_by_role("main", name="Files", exact=True)
    for n in (50, 500, 1000):
        folder = f"n{n}"

        def item(i, folder=folder):
            return view.get_by_title(f"{folder}/{i:04}.txt", exact=True)

        with measure(f"folder-{n}-open"):
            view.get_by_title(folder, exact=True).click()
            item(0).wait_for()
            expect(view.locator(".dir-entry")).to_have_count(50)
        if n > 50:
            with measure(f"folder-{n}-page"):
                button(view, "Next page").click()
                item(50).wait_for()
        with measure(f"folder-{n}-search"):
            view.get_by_label("Search filenames").fill(f"{n - 1:04}.txt")
            expect(view.locator(".dir-entry")).to_have_count(1)
            item(n - 1).wait_for()
        with measure(f"folder-{n}-select"):
            item(n - 1).focus()
            expect(item(n - 1)).to_be_focused()
        with measure(f"folder-{n}-preview"):
            item(n - 1).press("Enter")
            expect(view.locator(".fileviewer-code")).to_contain_text("Survey fixture")
        with measure(f"folder-{n}-breadcrumb"):
            view.get_by_role("navigation", name="Folder path").get_by_role(
                "button"
            ).first.click()
            view.get_by_title(folder, exact=True).wait_for()
        with measure(f"folder-{n}-reopen"):
            view.get_by_title(folder, exact=True).click()
            item(0).wait_for()
        button(view, "Parent").click()
    index(view, "plan.md")
    with measure("index-search"):
        view.get_by_label("Search scope").select_option("content")
        view.get_by_label("Search indexed content").fill("Atlas audit")
        expect(view.locator(".dir-entry")).to_contain_text("Friday")
    view.get_by_label("Search scope").select_option("folder")
    view.get_by_label("Search filenames").fill("")
    button(actions(view, "plan.md"), "Ask AI").click()
    message(page, "What is the Atlas audit deadline?")
    for i in (1, 2):
        with measure(f"evidence-{i}"):
            page.locator(".run-details .citation-link").first.click()
            expect(page.locator(".source-excerpt")).to_contain_text("Friday")
        with measure(f"citation-files-{i}"):
            button(page, "Open document").click()
            expect(view.locator("[data-cited=true]").last).to_contain_text("Friday")
        with measure(f"return-assistant-{i}"):
            button(view, "Return to conversation").click()
            page.locator(".run-details .citation-link").first.wait_for()
    new_chat(page, "Active task")
    with measure("submit-active"):
        entry.fill("Hold for review")
        entry.press("Enter")
        expect(page.locator(".run-state")).to_contain_text("running")
    page.locator(".execution summary").first.click()
    with measure("monitor-active"):
        button(page, "Monitor this run").click()
        expect(
            page.get_by_role("region", name="Selected run").locator(".run-state")
        ).to_contain_text("running")
    with measure("cancel-active"):
        button(page, "Cancel run").click()
        expect(
            page.get_by_role("region", name="Selected run").locator(".run-state")
        ).to_contain_text("cancelled")
    for i in (1, 2):
        for appname, target in (
            ("Memory", page.get_by_label("Search memory")),
            ("Approvals", page.get_by_text("Workspace approvals", exact=True)),
            ("Settings", button(page, "Appearance")),
            ("Assistant", entry),
            ("Tasks", button(page, "Refresh tasks")),
        ):
            with measure(f"{appname}-{i}"):
                nav(appname)
                target.wait_for()
            if appname == "Settings":
                button(page, "Appearance").click()
                with measure(f"theme-{i}"):
                    theme = "light" if i == 1 else "dark"
                    page.locator(".appearance select").select_option(theme)
                    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    nav("Assistant")
    if dev:
        # Observe normal foreground polling. Dispatching online would also refresh the active transcript.
        monitor = page.get_by_title("Notification Center", exact=True)
        prior = monitor.get_attribute("aria-label")
        rid = app.state.history.begin(ids[50], "Notice measurement")
        app.state.history.finish(rid, "completed")
        with measure("notification-delivery"):
            expect(monitor).not_to_have_attribute("aria-label", prior, timeout=21000)
    with measure("viewport"):
        page.set_viewport_size({"width": 390, "height": 844})
        button(page, "Open navigation").wait_for()
    with measure("drawer"):
        button(page, "Open navigation").click()
        page.get_by_role("dialog", name="Workspace navigation").wait_for()
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("baseline", "candidate", "development"))
    arm = parser.parse_args().arm
    dev = arm == "development"
    with tempfile.TemporaryDirectory(prefix="p803-scale-") as tmp:
        root = Path(tmp)
        isolate(root / "profile", True)
        docs, app, _ = fixture(root)
        for n in (50, 500, 1000):
            folder = docs / f"n{n}"
            folder.mkdir()
            for i in range(n):
                (folder / f"{i:04}.txt").write_text("Survey fixture", encoding="utf8")
        (docs / "plan.md").write_text(
            "Site inspection\nThe Atlas audit deadline is Friday.", encoding="utf8"
        )
        with frontend("development" if dev else "production") as vite:
            if not dev:
                app.mount(
                    "/",
                    StaticFiles(directory=ROOT / ".dist/phase-8.03" / arm, html=True),
                )
            with (
                vite.serve(app) if dev else serve(app) as origin,
                sync_playwright() as pw,
                local_browser(pw) as browser,
            ):
                ids = seed(app.state.history)
                page = browser.new_page(viewport={"width": 1366, "height": 850})
                if dev:
                    page.add_init_script(HOOK)
                faults = []
                page.on("pageerror", lambda _: faults.append(1))
                page.set_default_timeout(8000)
                page.goto(origin)
                repair(page, app)
                samples = exercise(page, app, ids, dev)
                assert not faults
                save(
                    arm + "-workflows.json",
                    {"browser": browser.version, "samples": samples},
                )


if __name__ == "__main__":
    main()
