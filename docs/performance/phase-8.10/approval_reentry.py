"""A consumed review link should not reopen a rejected preview on ordinary navigation."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save
from journeys import Host, visit
from nanobot.api.application import create_app
from phase2 import local_browser
from phase705 import button
from phase709 import preview
from phase712 import center, refresh
from playwright.sync_api import expect, sync_playwright


def check(root, arm):
    app = create_app(rehearsal=True)
    host = Host(None)
    try:
        with sync_playwright() as pw, local_browser(pw) as browser:
            p = browser.new_page()
            visit(host, p, app)
            file = app.state.workspace / "draft.txt"
            file.write_bytes(b"original")
            button(p, "Approvals").click()
            button(p, "Actions").click()
            preview(p, "edit", "draft.txt", "new")
            button(p, "Close").click()
            refresh(p)
            button(
                center(p).locator("li").filter(has_text="Approval required"),
                "Open approval",
            ).click()
            button(p, "Reject").click()
            expect(p.get_by_role("dialog").get_by_role("status")).to_contain_text(
                "reject"
            )
            button(p, "Close").click()
            button(p, "Files").click()
            requests = []
            p.on(
                "request",
                lambda r: requests.append(1) if r.url.endswith("/approval") else None,
            )
            button(p, "Approvals").click()
            expect(p.get_by_role("region", name="Approval history")).to_be_visible()
            p.wait_for_timeout(350)
            result = {
                "unexpected_review_reads": len(requests),
                "open_review_dialogs": p.locator("dialog.owner-actions[open]").count(),
                "original_bytes_preserved": file.read_bytes() == b"original",
            }
            save(HERE / ("approval-reentry-" + arm + ".json"), result)
            assert result == {
                "unexpected_review_reads": 0,
                "open_review_dialogs": 0,
                "original_bytes_preserved": True,
            }
    finally:
        host.stop()


if __name__ == "__main__":
    with private() as root:
        check(root, sys.argv[1])
