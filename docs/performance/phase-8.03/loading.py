"""Guard the deferred Files boundary through focus, chunk failure, retry and navigation."""

import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.with_name("phase-8.01"))]
from bench import isolate
from phase2 import StaticFiles, local_browser, new_chat, serve
from phase705 import button, fixture
from phase712 import repair
from playwright.sync_api import expect, sync_playwright
from replay import ROOT, save


def main():
    with tempfile.TemporaryDirectory(prefix="p803-retry-") as tmp:
        folder = Path(tmp)
        isolate(folder / "profile", True)
        docs, app, calls = fixture(folder)
        (docs / "study.txt").write_text("Synthetic survey.", encoding="utf8")
        app.mount("/", StaticFiles(directory=ROOT / "os_frontend/dist", html=True))
        with (
            serve(app) as origin,
            sync_playwright() as pw,
            local_browser(pw) as browser,
        ):
            page = browser.new_page()
            reads = []
            faults = []
            page.on("pageerror", lambda e: faults.append(type(e).__name__))
            page.on("request", lambda r: reads.append(urlsplit(r.url).path))
            page.goto(origin)
            repair(page, app)
            new_chat(page, "Recovery")
            entry = page.get_by_label("Message", exact=True)
            expect(entry).to_be_editable()
            entry.fill("Unsent survey draft")
            assert "/workspace/files" not in reads and not any(
                "/FileViewer-" in path for path in reads
            )
            pattern = "**/assets/FileViewer-*.js"
            page.route(pattern, lambda route: route.abort())
            button(page, "Files").press("Enter")
            retry = button(page, "Retry opening Files")
            expect(retry).to_be_visible()
            assert "/workspace/files" not in reads
            button(page, "Assistant").click()
            expect(entry).to_have_value("Unsent survey draft")
            button(page, "Files").click()
            page.unroute(pattern)
            retry.press("Enter")
            row = page.get_by_title("study.txt", exact=True)
            expect(row).to_be_visible()
            row.press("Enter")
            expect(page.locator(".fileviewer-code")).to_have_text("Synthetic survey.")
            button(page, "Assistant").click()
            expect(entry).to_have_value("Unsent survey draft")
            page.close()

            # Let an in-flight feature module finish after the paired shell has unmounted.
            app.state.sessions.issue_code()
            page = browser.new_page()
            held = []
            reads.clear()
            page.on("request", lambda r: reads.append(urlsplit(r.url).path))
            page.on("pageerror", lambda e: faults.append(type(e).__name__))
            page.route(pattern, lambda route: held.append(route))
            page.goto(origin)
            repair(page, app)
            button(page, "Files").click()
            page.get_by_text("Opening Files…", exact=True).wait_for()
            app.state.sessions.until = 0
            page.evaluate("window.dispatchEvent(new Event('online'))")
            expect(page.get_by_label("Pairing code")).to_be_visible()
            assert len(held) == 1
            with page.expect_event(
                "requestfinished", predicate=lambda r: "/FileViewer-" in r.url
            ):
                held[0].continue_()
            page.evaluate(
                "() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"
            )
            assert "/workspace/files" not in reads
            expect(page.get_by_role("main", name="Files")).to_have_count(0)
            assert not faults and not calls
            save(
                "loading.json",
                {
                    "deferred_before_intent": True,
                    "failed_fetch_contained": True,
                    "keyboard_retry": True,
                    "draft_preserved": True,
                    "expired_during_module_load_no_file_request": True,
                    "provider_calls": 0,
                    "page_errors": 0,
                },
            )


if __name__ == "__main__":
    main()
