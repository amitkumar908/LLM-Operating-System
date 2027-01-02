"""Compare reachable DOM and listeners at a matched screen after mixed workflows."""

import argparse
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import isolate
from browser_audit import FRAME
from phase2 import StaticFiles, local_browser, serve
from phase705 import button, fixture
from phase711 import launch
from phase712 import center, repair
from playwright.sync_api import expect, sync_playwright
from replay import ROOT, save
from workflows import seed


def exercise(p, app, ids, assert_visible):
    repair(p, app)
    cdp = p.context.new_cdp_session(p)
    entry = p.get_by_label("Message", exact=True)
    select = p.get_by_label("Conversation", exact=True)
    messages = p.get_by_role("region", name="Conversation history").locator(
        "article.term-msg"
    )
    rows = []

    def visible(locator):
        if assert_visible:
            expect(locator).to_be_visible()
        else:
            locator.wait_for()

    def census():
        return {
            **cdp.send("Memory.getDOMCounters"),
            "heap": cdp.send("Runtime.getHeapUsage")["usedSize"],
            "attached_elements": p.evaluate("document.querySelectorAll('*').length"),
        }

    for i in range(9):
        select.select_option(ids[1000])
        expect(messages.last).to_contain_text("Archive 1000 entry 499.")
        expect(messages).to_have_count(40)
        button(p, "Load older messages").click()
        expect(messages).to_have_count(80)
        button(p, "Files").click()
        p.get_by_title("survey.txt", exact=True).press("Enter")
        expect(p.locator(".fileviewer-code")).to_contain_text("Survey fixture")
        button(p, "Back").click()
        visible(p.get_by_title("survey.txt", exact=True))
        for route, control in (
            ("Memory", p.get_by_label("Search memory")),
            ("Tasks", button(p, "Refresh tasks")),
            ("Approvals", p.get_by_text("Workspace approvals", exact=True)),
            ("Settings", button(p, "Appearance")),
        ):
            button(p, route).click()
            visible(control)
        launch(p)
        p.keyboard.press("Escape")
        center(p)
        p.keyboard.press("Escape")
        button(p, "Desktop").click()
        button(p, "Open Settings window").click()
        win = p.get_by_role("region", name="Settings", exact=True)
        visible(button(win, "Appearance"))
        button(win, "Close").click()
        button(p, "Assistant").click()
        select.select_option(ids[50])
        expect(messages).to_have_count(40)
        expect(messages.last).to_contain_text("Archive 50 entry 24.")
        expect(entry).to_be_editable()
        p.evaluate(FRAME)
        if i in (0, 2, 5, 8):
            before = census()
            cdp.send("HeapProfiler.collectGarbage")
            rows.append({"cycle": i + 1, "before_gc": before, "after_gc": census()})
    cdp.send("Runtime.discardConsoleEntries")
    cdp.send("HeapProfiler.collectGarbage")
    rows[-1]["after_console_cleanup"] = census()
    from heap_paths import inspect

    rows[-1]["retaining_paths"] = inspect(cdp)
    cdp.send("DOM.enable")
    detached = cdp.send("DOM.getDetachedDomNodes")["detachedNodes"]
    types = {}
    for tree in detached:
        node = tree["treeNode"]
        attrs = dict(
            zip(node.get("attributes", [])[::2], node.get("attributes", [])[1::2])
        )
        label = node["nodeName"] + "." + attrs.get("class", "").split(" ")[0]
        types[label] = types.get(label, 0) + 1
    rows[-1]["detached_root_types"] = types
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--assert-visible",
        action="store_true",
        help="Use visibility assertions in place of locator.wait_for",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="p803-gc-") as tmp, ExitStack() as stack:
        root = Path(tmp)
        isolate(root / "profile", True)
        pw = stack.enter_context(sync_playwright())
        results = {}
        for arm in ("baseline", "candidate"):
            folder = root / arm
            folder.mkdir()
            docs, app, _ = fixture(folder)
            (docs / "survey.txt").write_text("Survey fixture", encoding="utf8")
            app.mount(
                "/", StaticFiles(directory=ROOT / ".dist/phase-8.03" / arm, html=True)
            )
            with serve(app) as origin, local_browser(pw) as browser:
                ids = seed(app.state.history)
                page = browser.new_page(viewport={"width": 1366, "height": 850})
                faults = []
                page.on("pageerror", lambda _, faults=faults: faults.append(1))
                page.goto(origin)
                results[arm] = exercise(page, app, ids, args.assert_visible)
                assert not faults
        save(
            "mixed-retention-expect.json"
            if args.assert_visible
            else "mixed-retention.json",
            results,
        )


if __name__ == "__main__":
    main()
