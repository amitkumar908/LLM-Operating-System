"""Time cold and warm Files navigation from genuine grounded source evidence."""

import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import isolate, stats
from browser_audit import FRAME
from journeys import message
from nanobot.session.retrieval import refresh
from phase2 import StaticFiles, local_browser, new_chat, serve
from phase705 import button, fixture
from phase711 import launch
from phase712 import repair
from playwright.sync_api import expect, sync_playwright
from replay import ROOT, save


def sample(browser, app, origin, pair):
    with browser.new_context(service_workers="block") as ctx:
        p = ctx.new_page()
        p.goto(origin)
        repair(p, app)
        result = {}
        for state in ("first", "repeat"):
            start = time.perf_counter()
            launch(p)
            p.evaluate(FRAME)
            result["palette_" + state] = round((time.perf_counter() - start) * 1000, 2)
            p.keyboard.press("Escape")
        new_chat(p, f"Source inspection {pair}")
        button(p, "Documents").click()
        message(p, "What is the Atlas audit deadline?")
        assert p.evaluate(
            "performance.getEntriesByType('resource').every(e=>!new URL(e.name).pathname.includes('/FileViewer-'))"
        )
        for state in ("first", "repeat"):
            p.locator(".run-details .citation-link").first.click()
            expect(p.locator(".source-excerpt")).to_contain_text("Friday")
            start = time.perf_counter()
            button(p, "Open document").click()
            cited = p.locator("[data-cited=true]").last
            expect(cited).to_be_visible()
            expect(cited).to_contain_text("Friday")
            p.evaluate(FRAME)
            result[state] = round((time.perf_counter() - start) * 1000, 2)
            button(p, "Return to conversation").click()
        return result


def main():
    with tempfile.TemporaryDirectory(prefix="p803-cite-") as tmp, ExitStack() as stack:
        root = Path(tmp)
        isolate(root / "profile", True)
        servers = {}
        for arm in ("baseline", "candidate"):
            folder = root / arm
            folder.mkdir()
            docs, app, _ = fixture(folder)
            (docs / "plan.md").write_text(
                "The Atlas audit deadline is Friday.", encoding="utf8"
            )
            app.mount(
                "/", StaticFiles(directory=ROOT / ".dist/phase-8.03" / arm, html=True)
            )
            servers[arm] = app, stack.enter_context(serve(app))
            refresh(app.state.history, ["plan.md"])
        pw = stack.enter_context(sync_playwright())
        browser = stack.enter_context(local_browser(pw))
        rows = []
        for i in range(20):
            for arm in (
                ("baseline", "candidate") if i % 2 == 0 else ("candidate", "baseline")
            ):
                app, origin = servers[arm]
                app.state.sessions.issue_code()
                rows.append({"arm": arm, "pair": i, **sample(browser, app, origin, i)})
        save(
            "citations.json",
            {
                "conditions": "Each arm gets a fresh browser context and real grounded run. Driver click through highlighted source and two animation frames, milliseconds.",
                "rows": rows,
                "summary": {
                    arm: {
                        k: stats([r[k] for r in rows if r["arm"] == arm])
                        for k in ("first", "repeat", "palette_first", "palette_repeat")
                    }
                    for arm in servers
                },
            },
        )


if __name__ == "__main__":
    main()
