"""Verify Memory Manager against the production bundle and isolated paired services."""

import json
import threading
from pathlib import Path
from urllib.parse import urlsplit

from phase2 import StaticFiles, create_app, desktop, local_browser, new_chat, serve
from phase705 import button, fixture
from playwright.sync_api import expect, sync_playwright


def memory(page):
    button(page, "Memory").click()
    return page.get_by_role("main", name="Memory")


def pair(page, app):
    page.get_by_label("Pairing code").fill(app.state.sessions.code)
    button(page, "Open workspace").click()


def test_memory_lifecycle_keyboard_and_export(tmp_path):
    _, app, _ = fixture(tmp_path)
    with desktop(app) as p:
        new_chat(p, "Project desk")
        view = memory(p)
        expect(view.get_by_text("No saved memories in this conversation.")).to_be_visible()
        button(view, "Add memory").focus()
        p.keyboard.press("Enter")
        save = button(view, "Save memory")
        assert save.is_disabled()
        value = "मुझे संक्षिप्त project explanations पसंद हैं।"
        assert not value.isascii()
        view.get_by_label("Memory content").fill(value)
        view.get_by_label("Subject (optional", exact=False).fill("Responses")
        view.get_by_label("Memory category").select_option("project")
        save.click()
        details = view.get_by_role("region", name="Memory details")
        expect(details).to_contain_text(value)
        expect(details).to_contain_text("Owner reviewed")
        p.reload()
        pair(p, app)
        view = memory(p)
        view.get_by_label("Search memory").fill("संक्षिप्त")
        expect(view.locator(".memory-list li")).to_have_count(1)
        view.get_by_label("Category", exact=True).select_option("fact")
        expect(view.get_by_text("No matching memories.")).to_be_visible()
        button(view, "Clear filters").click()
        view.locator(".memory-list button").click()
        button(view, "Edit memory").click()
        view.get_by_label("Memory content").fill("Cancelled proposal")
        button(view, "Cancel edit").click()
        expect(details).to_contain_text(value)
        button(view, "Edit memory").click()
        view.get_by_label("Memory content").fill(value + " SQLite")
        view.get_by_label("Expires (", exact=False).fill("2099-01-15T12:30")
        button(view, "Save memory").click()
        expect(details).to_contain_text("Revision 2")
        view.get_by_label("Expiration", exact=True).select_option("scheduled")
        expect(view.locator(".memory-list li")).to_have_count(1)
        button(view, "Clear filters").click()
        for body in (value + " SQLite", "Conflicting project preference"):
            button(view, "Add memory").click()
            view.get_by_label("Memory content").fill(body)
            view.get_by_label("Subject (optional", exact=False).fill("Responses")
            button(view, "Save memory").click()
            expect(view.get_by_role("status").filter(has_text="already")).to_be_visible()
            button(view, "Cancel edit").click()
        button(view, "Add memory").click()
        view.get_by_label("Memory content").fill("api_key=synthetic-only")
        button(view, "Save memory").click()
        expect(view.get_by_text("Sensitive text cannot be saved.", exact=False)).to_be_visible()
        button(view, "Cancel edit").click()
        with p.expect_download() as download:
            button(view, "Export conversation memories").click()
        exported = json.loads(Path(download.value.path()).read_text(encoding="utf8"))
        assert len(exported["records"]) == 1 and exported["records"][0]["body"] == value + " SQLite"
        button(view, "Forget memory").click()
        button(view, "Keep memory").click()
        expect(details).to_contain_text(value)
        button(view, "Edit memory").click()
        view.get_by_label("Memory content").fill("Draft survives minimize")
        button(p, "Minimize Memory").click()
        button(p, "Restore Memory").click()
        expect(view.get_by_label("Memory content")).to_have_value("Draft survives minimize")
        button(view, "Cancel edit").click()
        p.set_viewport_size({"width": 360, "height": 800})
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        button(view, "Expire now").click()
        button(view, "Confirm expire now").click()
        expect(view.get_by_text("No saved memories in this conversation.")).to_be_visible()


def test_scoped_provenance_and_stale_document(tmp_path):
    docs, app, _ = fixture(tmp_path)
    file = docs / "source.md"
    file.write_text("The Atlas project deadline is Friday.")
    with desktop(app) as p:
        new_chat(p, "Origin")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        from nanobot.session import retrieval

        retrieval.refresh(store, ["source.md"])
        base = p.url.rstrip("/")
        headers = {"Authorization": "Bearer " + app.state.sessions.token, "Origin": base}
        prompt = "What is the Atlas project deadline?"
        res = p.request.post(
            base + "/library/conversations/" + cid + "/turns",
            headers=headers,
            data={"prompt": prompt, "search_query": prompt, "evidence_mode": "select_quotes"},
        )
        assert res.ok, res.text()
        p.reload()
        pair(p, app)
        button(p, "Review as memory").first.click()
        view = p.get_by_role("main", name="Memory")
        expect(view.get_by_label("Memory content")).to_have_value(prompt)
        view.get_by_label("Memory content").fill("Review Atlas project deadlines")
        button(view, "Save memory").click()
        expect(view.get_by_role("region", name="Memory details")).to_contain_text(
            "owner reviewed user message"
        )
        button(view, "Inspect originating turn").click()
        expect(view.get_by_text("Originating turn · completed")).to_be_visible()
        link = view.locator(".memory-manager .citation-link")
        expect(link).to_be_visible()
        link.click()
        expect(p.locator(".source-content")).to_contain_text("Friday")
        button(p, "Close source").click()
        file.write_text("Fixture changed outside the application.")
        button(view, "Inspect originating turn").click()
        expect(view.get_by_text("stale or unavailable", exact=False)).to_be_visible()
        button(view, "Open source conversation").click()
        expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
        new_chat(p, "Second")
        dst = p.get_by_label("Conversation", exact=True).input_value()
        view = memory(p)
        expect(view.get_by_text("No saved memories in this conversation.")).to_be_visible()
        view.get_by_label("Memory conversation").select_option(cid)
        view.locator(".memory-list button").click()
        view.get_by_label("Use in another conversation").select_option(dst)
        button(view, "Link memory").click()
        expect(
            view.get_by_text("Linked to the selected conversation.", exact=False)
        ).to_be_visible()
        view.get_by_label("Memory conversation").select_option(dst)
        view.get_by_label("Origin", exact=True).select_option("linked")
        view.locator(".memory-list button").click()
        expect(view.get_by_role("region", name="Memory details")).to_contain_text("Origin")
        headers["Authorization"] = "Bearer " + app.state.sessions.token
        deleted = p.request.delete(base + "/library/conversations/" + cid, headers=headers)
        assert deleted.status == 204
        button(view, "Open source conversation").click()
        expect(view.get_by_role("status").filter(has_text="unavailable")).to_be_visible()
        button(view, "Refresh memory").click()
        expect(view.get_by_text("No matching memories.")).to_be_visible()
        assert file.read_text() == "Fixture changed outside the application."


def test_paging_stale_edit_delayed_read_and_recovery(tmp_path, monkeypatch):
    from nanobot.session import memory_manager

    _, app, _ = fixture(tmp_path)
    entered, finish = threading.Event(), threading.Event()
    original = memory_manager.page

    def delayed(store, cid, term, *args):
        if term == "earlier":
            entered.set()
            finish.wait(5)
        return original(store, cid, term, *args)

    monkeypatch.setattr(memory_manager, "page", delayed)
    with desktop(app) as p:
        new_chat(p, "Paged")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        ids = [app.state.history.remember(cid, f"Record {i:02}", "fact") for i in range(23)]
        app.state.history.remember(cid, "Revised first", "fact", mid=ids[0], revision=1)
        button(p, "Application launcher").click()
        dialog = p.get_by_role("dialog", name="Application launcher")
        dialog.get_by_role("button", name="Memory", exact=False).click()
        view = p.get_by_role("main", name="Memory")
        expect(view.locator(".memory-list li")).to_have_count(20)
        expect(view.locator(".memory-list li").first).to_contain_text("Revised first")
        view.get_by_label("Sort memories").select_option("created")
        expect(view.locator(".memory-list li").first).to_contain_text("Record 22")
        button(view, "Next page").click()
        expect(view.locator(".memory-list li")).to_have_count(3)
        button(view, "Previous page").click()
        view.get_by_label("Sort memories").select_option("updated")
        view.locator(".memory-list button").first.click()
        button(view, "Edit memory").click()
        view.get_by_label("Memory content").fill("Reviewed revision")
        app.state.history.remember(cid, "Other tab edit", "fact", mid=ids[0], revision=2)
        button(view, "Save memory").click()
        expect(view.get_by_text("Current revision 3", exact=False)).to_contain_text(
            "Other tab edit"
        )
        expect(view.get_by_label("Memory content")).to_have_value("Reviewed revision")
        button(view, "Apply draft to reviewed revision").click()
        button(view, "Save memory").click()
        expect(view.get_by_role("region", name="Memory details")).to_contain_text("Revision 4")
        button(view, "Forget memory").click()
        button(view, "Confirm forget memory").click()
        expect(view.get_by_text("of 22 memories", exact=False)).to_be_visible()
        search = view.get_by_label("Search memory")
        with p.expect_request(lambda req: "term=earlier" in req.url):
            search.fill("earlier")
        for _ in range(30):
            if entered.is_set():
                break
            p.wait_for_timeout(100)
        assert entered.is_set()
        search.fill("Record 19")
        expect(view.locator(".memory-list li")).to_have_count(1)
        finish.set()
        expect(view.locator(".memory-list li")).to_contain_text("Record 19")
        p.context.set_offline(True)
        button(view, "Refresh memory").click()
        expect(view.get_by_role("alert")).to_contain_text("Connection interrupted")
        p.context.set_offline(False)
        button(view, "Refresh memory").click()
        expect(view.locator(".memory-list li")).to_contain_text("Record 19")


def test_workspace_replacement_drops_memory_and_draft(tmp_path):
    assets = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"

    def mount(name):
        root = tmp_path / name
        root.mkdir()
        app = create_app(workspace=root, history_directory=tmp_path / "history")
        app.mount("/", StaticFiles(directory=assets, html=True))
        return app

    old, new = mount("Old"), mount("New")
    with (
        sync_playwright() as pw,
        local_browser(pw) as browser,
        browser.new_context(service_workers="block") as ctx,
    ):
        p = ctx.new_page()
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
            p.goto(origin)
            pair(p, old)
            new_chat(p, "Original conversation")
            cid = p.get_by_label("Conversation", exact=True).input_value()
            old.state.history.remember(cid, "Private synthetic note", "fact")
            view = memory(p)
            view.locator(".memory-list button").click()
            button(view, "Edit memory").click()
        with serve(new, port):
            button(view, "Refresh memory").click()
            pair(p, new)
            view = memory(p)
            expect(view.get_by_text("Persistent memory belongs", exact=False)).to_be_visible()
            assert "Private synthetic note" not in p.locator("body").inner_text()
            assert not view.locator("textarea").count()
