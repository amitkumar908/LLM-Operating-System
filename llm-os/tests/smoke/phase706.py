"""Phase 7.06 acceptance against Chrome, the production bundle and disposable files."""

import os
import threading
from pathlib import Path
from urllib.parse import urlsplit

from phase2 import StaticFiles, create_app, desktop, local_browser, new_chat, serve
from phase705 import button, fixture, watch
from playwright.sync_api import expect, sync_playwright


def files(p):
    button(p, "Files").click()
    return p.get_by_role("main", name="Files")


def actions(view, path=None):
    button(view, "Actions for " + path if path else "File actions").click()
    return view.get_by_role("dialog", name="File actions")


def index(view, path):
    dialog = actions(view, path)
    button(dialog, "Index document").click()
    expect(dialog).not_to_be_visible()
    expect(view.get_by_title(path, exact=True)).to_contain_text("In index")


def test_navigation_metadata_preview_and_keyboard(tmp_path):
    docs, app, _ = fixture(tmp_path)
    nested = docs / "Field notes" / "Deep level"
    nested.mkdir(parents=True)
    (docs / "Empty").mkdir()
    name = "मानचित्र " + "long-name-" * 9 + ".md"
    (nested / name).write_text(
        "# Field notes\n\nRiver site. River bank.\n\n<details>inert</details>", encoding="utf8"
    )
    (docs / "alpha.txt").write_text("")
    (docs / "zeta.py").write_text("print('text only')")
    os.utime(docs / "alpha.txt", (1_700_000_000,) * 2)
    (docs / "payload.bin").write_bytes(b"\x00\x01")
    (docs / "large.txt").write_text("large\n" * 40000)
    (docs / "gone.txt").write_text("temporary")
    with desktop(app) as p:
        view = files(p)
        expect(view.get_by_title("alpha.txt", exact=True)).to_contain_text("0 B")
        expect(view.get_by_title("Empty", exact=True)).to_contain_text("—")
        view.get_by_label("Filter").select_option("documents")
        expect(view.get_by_title("payload.bin", exact=True)).to_have_count(0)
        names = view.locator(".dir-name")
        expect(names.first).to_have_text("alpha.txt")
        button(view, "Sort direction").click()
        expect(names.first).to_have_text("large.txt")
        view.get_by_label("Sort by").select_option("size")
        expect(names.first).to_have_text("large.txt")
        view.get_by_label("Sort by").select_option("modified")
        expect(names.last).to_have_text("alpha.txt")
        view.get_by_label("Filter").select_option("folders")
        view.get_by_title("Empty", exact=True).click()
        expect(view.get_by_text("Empty directory")).to_be_visible()
        button(view, "Parent").click()
        view.get_by_title("Field notes", exact=True).click()
        view.get_by_title("Field notes/Deep level", exact=True).click()
        path = "Field notes/Deep level/" + name
        row = view.get_by_title(path, exact=True)
        row.focus()
        row.press("Shift+F10")
        dlg = view.get_by_role("dialog", name="File actions")
        expect(dlg).to_contain_text(path)
        p.keyboard.press("Escape")
        row.press("Enter")
        expect(view.locator(".fileviewer-code")).to_contain_text("River site")
        view.get_by_label("Find in preview").fill("River")
        expect(view.get_by_text("1 of 2")).to_be_visible()
        button(view, "Next match").click()
        expect(view.get_by_text("2 of 2")).to_be_visible()
        button(view, "Previous match").click()
        button(view, "Render Markdown").click()
        expect(view.locator(".explorer-preview h1")).to_have_text("Field notes")
        assert not view.locator(".explorer-preview details").count()
        button(view, "Field notes").click()
        expect(view.get_by_title("Field notes/Deep level", exact=True)).to_be_visible()
        button(view, "Back").click()
        expect(view.locator(".fileviewer-code")).to_be_visible()
        button(view, "Forward").click()
        button(view, "⌂ workspace").click()
        view.get_by_title("large.txt", exact=True).click()
        expect(view.get_by_text("Partial preview", exact=False)).to_be_visible()
        assert view.locator(".source-line").count() == 400
        button(view, "Parent").click()
        view.get_by_title("payload.bin", exact=True).click()
        expect(view.get_by_text("This format has no text preview.", exact=False)).to_be_visible()
        button(view, "Parent").click()
        expect(view.get_by_title("gone.txt", exact=True)).to_be_visible()
        (docs / "gone.txt").unlink()
        view.get_by_title("gone.txt", exact=True).click()
        expect(view.get_by_role("alert")).to_contain_text("unavailable")
        button(view, "Parent").click()
        (docs / "added.txt").write_text("added")
        button(view, "Refresh").click()
        expect(view.get_by_title("added.txt", exact=True)).to_be_visible()
        entries = view.locator(".explorer .dir-entry:visible")
        entries.first.focus()
        entries.first.press("ArrowDown")
        expect(entries.nth(1)).to_be_focused()
        p.set_viewport_size({"width": 360, "height": 800})
        expect(view.get_by_title("added.txt", exact=True)).to_be_visible()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        view.get_by_title("added.txt", exact=True).click()
        expect(view.locator(".source-line")).to_have_text("added")
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        view.locator(".source-line").evaluate(
            "(line) => {const r=document.createRange(); r.selectNodeContents(line); const s=getSelection(); s.removeAllRanges(); s.addRange(r);}"
        )
        button(view, "Copy selected text").click()
        expect(view.get_by_text("Selection copied.")).to_be_visible()
        assert p.evaluate("navigator.clipboard.readText()") == "added"
        dlg = actions(view)
        button(dlg, "Copy relative path").click()
        expect(dlg.get_by_text("Relative path copied.")).to_be_visible()
        assert p.evaluate("navigator.clipboard.readText()") == "added.txt"


def test_index_search_assistant_comparison_and_cited_navigation(tmp_path):
    docs, app, calls = fixture(tmp_path)
    for folder, day in (("West", "Friday"), ("East", "Tuesday"), ("Other", "Sunday")):
        (docs / folder).mkdir()
        (docs / folder / "plan.md").write_text(
            "Background\n" * 12 + f"The Atlas audit deadline is {day}."
        )
    with desktop(app) as p:
        errors, submissions = watch(p)
        new_chat(p, "Atlas")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        view = files(p)
        scope = view.get_by_label("Search scope")
        scope.select_option("content")
        view.get_by_label("Search indexed content").fill("Atlas")
        expect(view.get_by_text("No indexed documents.")).to_be_visible()
        scope.select_option("workspace")
        view.get_by_label("Search filenames").fill("plan.md")
        expect(view.locator(".dir-entry")).to_have_count(3)
        for folder in ("West", "East", "Other"):
            index(view, folder + "/plan.md")
        dlg = actions(view, "West/plan.md")
        button(dlg, "Refresh index").click()
        expect(view.get_by_text("Already current. No index changes.")).to_be_visible()
        scope.select_option("content")
        view.get_by_label("Search indexed content").fill("Atlas audit")
        expect(view.locator(".dir-entry")).to_have_count(3)
        view.get_by_title("West/plan.md", exact=True).click()
        expect(view.locator("[data-cited=true]").last).to_contain_text("Friday")
        dlg = actions(view)
        button(dlg, "Open containing folder").click()
        expect(view.get_by_title("West/plan.md", exact=True)).to_be_visible()
        dlg = actions(view, "West/plan.md")
        button(dlg, "Ask AI").click()
        expect(p.get_by_role("main", name="Assistant")).to_be_visible()
        assert p.get_by_label("Conversation", exact=True).input_value() == cid
        assert not submissions
        question = p.get_by_label("Message", exact=True)
        question.fill("What is the Atlas audit deadline?")
        question.press("Enter")
        cite = p.locator(".run-details .citation-link").first
        expect(cite).to_contain_text("plan.md")
        cite.click()
        button(p, "Open document").click()
        expect(view.locator("[data-cited=true]").last).to_contain_text("Friday")
        button(view, "Return to conversation").click()
        expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
        files(p)
        dlg = actions(view)
        button(dlg, "Summarize document").click()
        expect(question).to_have_value("Summarize this document using representative passages.")
        assert len(submissions) == 1
        button(p, "Send").click()
        expect(p.locator(".term-msg--assistant").last).to_contain_text("Extractive summary")
        assert submissions[-1]["document_action"] == "overview"
        files(p)
        dlg = actions(view)
        button(dlg, "Select for comparison").click()
        button(view, "⌂ workspace").click()
        view.get_by_title("East", exact=True).click()
        dlg = actions(view, "East/plan.md")
        button(dlg, "Compare documents").click()
        question.fill("What is the Atlas audit deadline?")
        question.press("Enter")
        expect(p.locator(".run-details .citation-link")).to_have_count(2)
        assert (
            submissions[-1]["compare_with"] == "East/plan.md"
            and submissions[-1]["document"] == "West/plan.md"
        )
        assert "Sunday" not in calls[-1] and len(submissions) == 3
        p.locator(".run-details .citation-link").first.click()
        panel = p.locator(".source-content")
        cited_path = panel.locator(".source-path").inner_text()
        (docs / cited_path).write_text("Edited source")
        button(p, "Open document").click()
        expect(view.get_by_role("alert")).to_contain_text("stale")
        assert not view.locator("[data-cited=true]").count()
        expected_errors = list(errors)
        assert len(expected_errors) == 1 and "409" in expected_errors[0]
        button(view, "Parent").click()
        scope.select_option("index")
        expect(
            view.locator(".dir-entry").and_(view.get_by_title(cited_path, exact=True))
        ).to_contain_text("outdated")
        dlg = actions(view, cited_path)
        button(dlg, "Refresh index").click()
        expect(
            view.locator(".dir-entry").and_(view.get_by_title(cited_path, exact=True))
        ).to_contain_text("indexed")
        dlg = actions(view, cited_path)
        button(dlg, "Remove from index").click()
        button(dlg, "Confirm index removal").click()
        expect(
            view.locator(".dir-entry").and_(view.get_by_title(cited_path, exact=True))
        ).to_have_count(0)
        assert (docs / cited_path).read_text() == "Edited source"
        assert errors == expected_errors


def test_slow_search_recovery_and_windows(tmp_path, monkeypatch):
    from nanobot.api import workspace

    docs, app, _ = fixture(tmp_path)
    (docs / "earlier.txt").write_text("Earlier")
    (docs / "latest.txt").write_text("Latest")
    entered, finish = threading.Event(), threading.Event()
    original = workspace.browse

    def delayed(state, path, page_size, offset, term, *args):
        if term == "earlier":
            entered.set()
            finish.wait(5)
        return original(state, path, page_size, offset, term, *args)

    monkeypatch.setattr(workspace, "browse", delayed)
    with desktop(app) as p:
        view = files(p)
        search = view.get_by_label("Search filenames")
        with p.expect_request(lambda req: "term=earlier" in req.url):
            search.fill("earlier")
        for _ in range(30):
            if entered.is_set():
                break
            p.wait_for_timeout(100)
        assert entered.is_set()
        search.fill("latest")
        expect(view.locator(".dir-name")).to_have_text("latest.txt")
        finish.set()
        button(view, "Clear search").click()
        expect(view.locator(".dir-name")).to_have_count(2)
        p.context.set_offline(True)
        button(view, "Refresh").click()
        expect(view.get_by_role("alert")).to_contain_text("Connection interrupted")
        p.context.set_offline(False)
        button(view, "Refresh").click()
        dlg = actions(view, "latest.txt")
        button(dlg, "Open in desktop window").click()
        win = p.locator(".window").filter(has=p.locator(".win-title", has_text="latest.txt"))
        expect(win.locator(".fileviewer-code")).to_have_text("Latest")
        button(win, "Minimize").click()
        button(p, "Files").click()
        dlg = actions(view, "latest.txt")
        button(dlg, "Open in desktop window").click()
        expect(win.locator(".fileviewer-code")).to_have_text("Latest")
        assert p.locator(".window").count() == 1


def test_workspace_replacement_and_rehearsal(tmp_path):
    first = tmp_path / "Old"
    first.mkdir()
    (first / "former.txt").write_text("previous workspace")
    second = tmp_path / "New"
    second.mkdir()
    (second / "current.txt").write_text("new workspace")
    assets = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"
    with (
        sync_playwright() as pw,
        local_browser(pw) as browser,
        browser.new_context(service_workers="block") as ctx,
    ):
        page = ctx.new_page()

        def mount(folder):
            app = create_app(workspace=folder, history_directory=tmp_path / "history")
            app.mount("/", StaticFiles(directory=assets, html=True))
            return app

        def pair(app):
            page.get_by_label("Pairing code").fill(app.state.sessions.code)
            button(page, "Open workspace").click()

        old = mount(first)
        with serve(old) as origin:
            port = urlsplit(origin).port
            ctx.route(
                "**/*",
                lambda r: (
                    r.continue_()
                    if urlsplit(r.request.url).netloc == urlsplit(origin).netloc
                    else r.abort()
                ),
            )
            page.goto(origin)
            pair(old)
            view = files(page)
            view.get_by_label("Search scope").select_option("workspace")
            view.get_by_label("Search filenames").fill("former")
            expect(view.locator(".dir-name")).to_have_text("former.txt")
        new = mount(second)
        with serve(new, port):
            button(view, "Refresh").click()
            pair(new)
            view = files(page)
            expect(view.locator(".dir-name")).to_have_text("current.txt")
            expect(view.get_by_label("Search filenames")).to_have_value("")
            assert "former.txt" not in page.locator("body").inner_text()
    rehearsal = create_app(rehearsal=True)
    with desktop(rehearsal) as p:
        view = files(p)
        button(view, "Rehearsal actions").click()
        button(p, "Actions").click()
        p.get_by_label("Workspace file").fill("trial.txt")
        p.get_by_label("Proposed text").fill("Approved trial")
        button(p, "Preview").click()
        assert not (rehearsal.state.workspace / "trial.txt").exists()
        button(p, "Approve").click()
        expect(p.get_by_role("status").filter(has_text="applied")).to_be_visible()
        p.get_by_label("Operation").select_option("rename")
        p.get_by_label("Workspace file").fill("trial.txt")
        p.get_by_label("New name").fill("renamed.txt")
        button(p, "Preview").click()
        button(p, "Reject").click()
        expect(p.get_by_role("status").filter(has_text="reject")).to_be_visible()
        assert (rehearsal.state.workspace / "trial.txt").read_text() == "Approved trial"
