"""Drive the actual approval dialog and inspect only synthetic files; record action counts."""

import json
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def run(arm):
    back = (ROOT / ".dist/phase-9-trial" if arm == "candidate" else ROOT) / "llm-os"
    sys.path[:0] = [str(back), str(back / "tests"), str(back / "tests/smoke")]
    from verify_phase3 import isolate

    with tempfile.TemporaryDirectory(prefix="p9-browser-") as folder:
        isolate(Path(folder) / "profile", True)
        from nanobot.api.application import create_app
        from phase2 import desktop
        from phase705 import button
        from phase709 import nav
        from phase712 import center, refresh
        from playwright.sync_api import expect

        app = create_app(rehearsal=True)
        result = []
        for width in [1280, 390] if arm == "candidate" else [1280]:
            with desktop(app) as page:
                page.set_viewport_size({"width": width, "height": 900})
                f = app.state.workspace / "demo.md"
                f.write_bytes(b"first\r\nsecond\r\n")
                nav(page, "Approvals")

                def edit(text, protect, f=f):
                    button(page, "Actions").click()
                    page.get_by_label("Operation", exact=True).select_option("edit")
                    page.get_by_label("Workspace file").fill(f.name)
                    page.get_by_label("Proposed text").fill(text)
                    if protect:
                        page.get_by_role(
                            "checkbox", name="Keep a temporary undo snapshot"
                        ).check()
                    button(page, "Preview").click()
                    button(page, "Approve").click()
                    expect(
                        page.get_by_role("dialog").get_by_role("status")
                    ).to_contain_text("applied")
                    button(page, "Close").click()

                edit("edited", arm == "candidate")
                assert f.read_bytes() == b"edited"
                if arm == "baseline":
                    start = time.perf_counter()
                    edit("first\r\nsecond\r\n", False)
                    assert f.read_bytes() == b"first\nsecond\n"
                    result.append(
                        {
                            "actions_to_confirm": 6,
                            "closing_dialog_extra": 1,
                            "recovered_from_external_copy": True,
                            "textarea_normalized_crlf_to_lf": True,
                            "automated_seconds_including_close": round(
                                time.perf_counter() - start, 3
                            ),
                        }
                    )
                    continue
                undo = button(page, "Undo edit to demo.md")
                expect(undo).to_be_visible()
                undo.focus()
                page.keyboard.press("Enter")
                preview = page.get_by_role("dialog")
                heading = preview.get_by_role("heading", name="restore · demo.md")
                expect(heading).to_be_focused()
                expect(
                    preview.get_by_text("Complete proposed content", exact=False)
                ).to_be_visible()
                assert f.read_bytes() == b"edited"
                page.keyboard.press("Escape")
                expect(preview).not_to_be_visible()
                preserved = f.read_bytes() == b"edited"
                expect(undo).to_be_focused()
                undo.click()
                button(page, "Reject").click()
                expect(preview.get_by_role("status")).to_contain_text("reject")
                button(page, "Close").click()
                assert f.read_bytes() == b"edited"
                start = time.perf_counter()
                undo.click()
                fits = preview.evaluate(
                    "(el)=>el.getBoundingClientRect().width<=innerWidth && el.scrollWidth<=el.clientWidth+2"
                )
                button(page, "Approve").click()
                expect(preview.get_by_role("status")).to_contain_text("uncertain")
                elapsed = time.perf_counter() - start
                button(page, "Close").click()
                details = page.get_by_role("region", name="Approval details")
                expect(details).to_contain_text("uncertain", ignore_case=True)
                button(details, "Open related task").click()
                expect(page.locator(".run-state")).to_contain_text(
                    "uncertain", ignore_case=True
                )
                refresh(page)
                dlg = center(page)
                notices = dlg.locator("li").filter(has_text="uncertain")
                notice_count = notices.count()
                page.keyboard.press("Escape")
                nav(page, "Files")
                row = page.locator(".dir-name").filter(has_text="demo.md")
                row.click()
                expect(page.get_by_text("edited", exact=True).first).to_be_visible()
                assert f.read_bytes() == b"edited"
                result.append(
                    {
                        "width": width,
                        "close_preserved": preserved,
                        "rejection_preserved": True,
                        "keyboard_open_escape_and_focus_return": True,
                        "dialog_fits": fits,
                        "actions_to_attempt": 2,
                        "automated_attempt_seconds": round(elapsed, 3),
                        "terminal": "uncertain",
                        "visible_uncertain_notices": notice_count,
                        "explorer_showed_current_contents": True,
                    }
                )
    (HERE / ("browser-" + arm + ".json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    run(sys.argv[1])
