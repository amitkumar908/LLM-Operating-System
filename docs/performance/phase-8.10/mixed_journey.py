"""Exercise conversation, file, memory, approval and window workflows in one paired session."""

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save
from journeys import Host, current, files, message, new_chat, visit
from nanobot.api.application import create_app
from phase2 import local_browser
from phase705 import button, fixture
from phase709 import preview
from phase711 import command
from phase712 import center, refresh
from playwright.sync_api import expect, sync_playwright


def study(root):
    _, injected, _ = fixture(root)
    app = create_app(rehearsal=True, local_provider=injected.state.local_provider)
    host = Host(None)
    start = time.perf_counter()
    try:
        with sync_playwright() as pw, local_browser(pw) as browser:
            p = browser.new_page(viewport={"width": 1366, "height": 850})
            visit(host, p, app)
            note = app.state.workspace / "mixed.txt"
            note.write_text("Original survey", encoding="utf8")
            new_chat(p, "Survey journal")
            cid = current(p)
            message(p, "Record the survey")
            for i in range(2):
                command(p, "Search conversations")
                field = p.get_by_label("Search apps and workspace files")
                field.fill("Survey journal")
                p.get_by_role("dialog").get_by_role(
                    "button", name="Survey journal"
                ).click()
                expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
                view = files(p)
                view.get_by_title("mixed.txt", exact=True).press("Enter")
                expect(view.locator(".fileviewer-code")).to_contain_text("survey")
                button(view, "Back").click()
                button(p, "Memory").click()
                if i == 0:
                    button(p, "Add memory").click()
                else:
                    p.locator(".memory-list button").first.click()
                    button(p, "Edit memory").click()
                p.get_by_label("Memory content").fill("Survey observation " + str(i))
                button(p, "Save memory").click()
                button(p, "Tasks").click()
                button(p, "Browse workspace history").click()
                p.locator(".task-list button").first.click()
                expect(p.locator(".run-state")).to_be_visible()
                button(p, "Approvals").click()
                button(p, "Actions").click()
                preview(p, "edit", note.name, "Updated survey")
                button(p, "Close").click()
                refresh(p)
                dlg = center(p)
                button(
                    dlg.locator("li").filter(has_text="Approval required").first,
                    "Open approval",
                ).click()
                decision = "Approve" if i else "Reject"
                button(p, decision).click()
                expect(p.get_by_role("dialog").get_by_role("status")).to_contain_text(
                    "processed" if i else "reject"
                )
                button(p, "Close").click()
                assert note.read_text(encoding="utf8") == (
                    "Updated survey" if i else "Original survey"
                )
                button(
                    p.get_by_role("navigation", name="Applications"), "Desktop"
                ).click()
                button(p, "Open Settings window").click()
                win = p.get_by_role("region", name="Settings", exact=True)
                button(win, "Minimize").click()
                button(p, "Settings (minimized)").click()
                button(win, "Close").click()
                expect(win).to_have_count(0)
            assert (
                app.state.history.active_transactions == 0
                and len(app.state.runs.jobs) == 0
            )
    finally:
        host.stop()
    assert app.state.history.lease is None
    return {
        "seconds": round(time.perf_counter() - start, 3),
        "rounds": 2,
        "identity_and_state_checks": True,
        "lease_released": True,
    }


if __name__ == "__main__":
    with private() as root:
        save(HERE / "mixed-journey.json", study(root))
