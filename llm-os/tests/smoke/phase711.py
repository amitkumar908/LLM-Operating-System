"""Universal launcher in the production desktop on paired synthetic workspaces."""

import time
from pathlib import Path
from statistics import median
from urllib.parse import urlsplit

from fastapi.staticfiles import StaticFiles
from phase2 import create_app, desktop, serve
from phase705 import button, fixture
from playwright.sync_api import expect, sync_playwright


def launch(p, query=""):
    button(p, "Command palette").click()
    dialog = p.get_by_role("dialog", name="Application launcher")
    field = dialog.get_by_label("Search apps and workspace files")
    expect(field).to_be_focused()
    if query:
        field.fill(query)
    return dialog, field


def command(p, query):
    dialog, field = launch(p, query)
    expect(dialog.locator(".launcher-result").first).to_be_visible()
    field.press("Enter")


def api(p, app, path, data):
    response = p.request.post(
        p.url + path,
        headers={
            "Origin": p.url.rstrip("/"),
            "Authorization": "Bearer " + app.state.sessions.token,
        },
        data=data,
    )
    assert response.ok, response.status
    return response.json()


def test_navigation_and_conversation_controls(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        trigger = button(p, "Command palette")
        trigger.focus()
        p.keyboard.press("Control+k")
        field = p.get_by_label("Search apps and workspace files")
        expect(field).to_be_focused()
        field.press("ArrowDown")
        results = p.locator(".launcher-result")
        expect(results.first).to_be_focused()
        p.keyboard.press("ArrowDown")
        expect(results.nth(1)).to_be_focused()
        p.keyboard.press("ArrowUp")
        expect(results.first).to_be_focused()
        p.keyboard.press("Escape")
        expect(trigger).to_be_focused()
        dialog, field = launch(p, "Open assistant")
        field.press("ArrowDown")
        expect(dialog.locator(".launcher-result").first).to_be_focused()
        p.keyboard.press("Enter")
        expect(p.get_by_role("main", name="Assistant")).to_be_visible()
        command(p, "start conversation")
        title = p.get_by_label("Conversation title")
        title.fill("मिशन notebook")
        title.press("Control+k")
        expect(title).to_be_focused()
        button(p, "Create chat").click()
        expect(p.get_by_role("option", name="मिशन notebook")).to_have_count(1)
        command(p, "Search conversations")
        field.fill("मिशन")
        p.get_by_role("dialog").get_by_role("button", name="मिशन notebook").click()
        expect(p.get_by_role("main", name="Assistant")).to_be_visible()
        command(p, "Rename selected conversation")
        expect(p.get_by_label("New conversation title")).to_have_value("मिशन notebook")
        button(p, "Back").click()
        button(p, "Delete").click()
        expect(button(p, "Confirm deletion")).to_be_visible()
        p.keyboard.press("Escape")
        assert len(app.state.history.conversations()) == 1
        for query, section in [
            ("model configuration", "AI models"),
            ("Workspace settings", "Workspace"),
            ("privacy settings", "Memory and privacy"),
            ("change theme", "Appearance"),
            ("Diagnostics", "Diagnostics"),
        ]:
            command(p, query)
            expect(p.get_by_role("heading", name=section, exact=True)).to_be_visible()
        command(p, "Settings")
        expect(p.get_by_role("main", name="Settings")).to_be_visible()
        command(p, "Keyboard shortcuts")
        expect(p.get_by_role("heading", name="Keyboard shortcuts")).to_be_visible()
        p.keyboard.press("Escape")
        dialog, field = launch(p)
        recent = dialog.get_by_role("region", name="Recent commands")
        expect(recent).to_be_visible()
        assert recent.locator("button").count() <= 5
        assert "मिशन" not in recent.inner_text()
        button(dialog, "Clear recent commands").click()
        expect(recent).to_have_count(0)
        field.fill("absolutely-no-match-here")
        expect(dialog.get_by_text("No matches", exact=True)).to_be_visible()
        p.keyboard.press("Escape")
        command(p, "Desktop")
        expect(p.get_by_role("main", name="Desktop")).to_be_visible()


def test_files_memory_tasks_and_approval(tmp_path):
    app = create_app(rehearsal=True)
    with desktop(app) as p:
        root = app.state.workspace
        for folder in ("North", "South"):
            (root / folder).mkdir()
            (root / folder / "Atlas.txt").write_text("Capybara report from " + folder)
        api(p, app, "library/documents/index", {"paths": ["South/Atlas.txt"]})
        command(p, "New chat")
        p.get_by_label("Conversation title").fill("Atlas survey")
        button(p, "Create chat").click()
        expect(p.get_by_role("option", name="Atlas survey")).to_have_count(1)
        cid = p.get_by_label("Conversation", exact=True).input_value()
        app.state.history.remember(cid, "Atlas supplies list", "fact")
        rid = app.state.history.begin(cid, "Synthetic task")
        app.state.history.finish(rid, "completed")
        dialog, _ = launch(p, "Atlas")
        files = dialog.get_by_role("region", name="Files", exact=True)
        expect(files.locator("button")).to_have_count(2)
        files.get_by_role("button", name="Atlas.txt South/Atlas.txt").click()
        win = p.get_by_role("region", name="Atlas.txt", exact=True)
        expect(win.get_by_text("Capybara report from South")).to_be_visible()
        command(p, "Review document actions")
        expect(p.get_by_role("dialog", name="File actions")).to_contain_text("South/Atlas.txt")
        button(p, "Close file actions").click()
        button(win, "Minimize").click()
        command(p, "Atlas.txt")
        expect(win).to_be_visible()
        assert p.locator(".window").count() == 1
        dialog, _ = launch(p, "Capybara")
        dialog.get_by_role("region", name="Documents", exact=True).locator("button").click()
        expect(p.get_by_role("main", name="Files")).to_contain_text("Capybara report from South")
        command(p, "open documents")
        expect(p.get_by_role("main", name="Files")).to_be_visible()
        dialog, _ = launch(p, "supplies")
        dialog.get_by_role("region", name="Memory", exact=True).locator("button").click()
        expect(p.get_by_role("region", name="Memory details")).to_contain_text(
            "Atlas supplies list"
        )
        command(p, "Memory")
        expect(p.get_by_role("main", name="Memory")).to_be_visible()
        command(p, "check running tasks")
        expect(p.get_by_label("Execution status")).to_have_value("active")
        command(p, "Show completed tasks")
        expect(p.get_by_label("Execution status")).to_have_value("completed")
        dialog, _ = launch(p, "Atlas survey")
        dialog.get_by_role("region", name="Tasks", exact=True).locator("button").click()
        expect(p.locator(".run-state")).to_contain_text("completed")
        command(p, "Inspect execution details")
        expect(p.locator("details.execution[open]")).to_contain_text(rid)
        assert len(app.state.history.export(cid)["runs"]) == 1
        command(p, "view approvals")
        expect(p.get_by_role("main", name="Approvals")).to_be_visible()
        pending = api(
            p,
            app,
            "actions",
            {"operation": "create", "target": "palette-note.txt", "content": "held"},
        )
        command(p, "Show pending approvals")
        expect(p.get_by_label("Approval decision")).to_have_value("pending")
        dialog, _ = launch(p, "palette-note")
        dialog.get_by_role("region", name="Approvals", exact=True).locator("button").click()
        expect(button(p, "Approve")).to_be_visible()
        p.keyboard.press("Control+k")
        expect(p.get_by_role("dialog", name="Application launcher")).to_have_count(0)
        assert pending["run"] in app.state.approvals and not (root / "palette-note.txt").exists()
        button(p, "Reject").click()
        expect(p.get_by_role("dialog")).to_contain_text("Request rejected")
        assert not (root / "palette-note.txt").exists()


def test_scoped_commands_preserve_execution_authority(tmp_path):
    root, app, calls = fixture(tmp_path)
    name = "Field " + "तट " * 20 + "review.txt"
    (root / name).write_text("Harbor timetable", encoding="utf-8")
    with desktop(app) as p:
        command(p, "new chat")
        title = "Survey " + "क्षेत्र " * 12
        p.get_by_label("Conversation title").fill(title)
        button(p, "Create chat").click()
        expect(p.get_by_role("option", name=title.strip())).to_have_count(1)
        cid = p.get_by_label("Conversation", exact=True).input_value()
        api(p, app, "library/documents/index", {"paths": [name]})
        dialog, _ = launch(p, "review.txt")
        dialog.get_by_role("region", name="Files", exact=True).locator("button").click()
        expect(p.get_by_text("Harbor timetable", exact=True)).to_be_visible()
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        command(p, "Copy relative path")
        assert p.evaluate("navigator.clipboard.readText()") == name
        command(p, "Prepare document summary")
        message = p.get_by_label("Message", exact=True)
        expect(message).to_have_value("Summarize this document using representative passages.")
        message.press("Shift+Enter")
        assert message.input_value().endswith("\n")
        assert not calls and not app.state.history.export(cid)["runs"]
        rid = app.state.history.begin(cid, "Controlled active receipt")
        dialog, _ = launch(p, "Survey")
        dialog.get_by_role("region", name="Tasks", exact=True).locator("button").click()
        expect(p.locator(".run-state")).to_contain_text("running")
        p.once("dialog", lambda d: d.dismiss())
        command(p, "Request task cancellation")
        expect(p.locator(".run-state")).to_contain_text("running")
        command(p, "Open originating conversation")
        expect(p.get_by_role("main", name="Assistant")).to_be_visible()
        app.state.history.finish(rid, "completed")
        assert len(app.state.history.export(cid)["runs"]) == 1 and not calls


def test_lifecycle_keyboard_and_network(tmp_path, capsys):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        requests = []
        mutations = []
        p.on(
            "request",
            lambda r: (
                requests.append(r.post_data_json["term"])
                if r.url.endswith("/palette-search")
                else mutations.append(urlsplit(r.url).path)
                if r.method not in ("GET", "HEAD")
                else None
            ),
        )
        dialog, field = launch(p)
        field.dispatch_event("compositionstart")
        field.fill("मिशन")
        field.dispatch_event("keydown", {"key": "Enter", "isComposing": True})
        p.wait_for_timeout(280)
        expect(dialog).to_be_visible()
        assert "मिशन" not in requests
        field.dispatch_event("compositionend")
        expect(dialog.get_by_text("No matches")).to_be_visible()
        # Hold an obsolete response while a newer query completes.
        held = []

        def delay(route):
            if route.request.post_data_json["term"] == "slow":
                held.append(route)
            else:
                route.continue_()

        p.route("**/library/palette-search", delay)
        field.fill("slow")
        p.wait_for_timeout(350)
        assert len(held) == 1
        field.fill("current")
        expect(dialog.get_by_text("No matches")).to_be_visible()
        held[0].fulfill(
            json={
                "items": [
                    {"group": "Files", "id": "old.txt", "title": "Obsolete hit", "description": ""}
                ],
                "limited": False,
            }
        )
        expect(dialog.get_by_text("Obsolete hit")).to_have_count(0)
        p.unroute("**/library/palette-search")
        p.route("**/library/palette-search", lambda route: route.abort())
        field.fill("offline")
        expect(dialog.get_by_role("alert")).to_contain_text("unavailable")
        p.unroute("**/library/palette-search")
        button(dialog, "Refresh files").click()
        expect(dialog.get_by_text("No matches")).to_be_visible()
        p.keyboard.press("Escape")
        durations = []
        cdp = p.context.new_cdp_session(p)
        cdp.send("HeapProfiler.collectGarbage")
        heap_before = cdp.send("Runtime.getHeapUsage")["usedSize"]
        before = cdp.send("Memory.getDOMCounters")
        document_id = cdp.send("Runtime.evaluate", {"expression": "document"})["result"]["objectId"]

        def key_listeners():
            listeners = cdp.send("DOMDebugger.getEventListeners", {"objectId": document_id})[
                "listeners"
            ]
            return sum(row["type"] == "keydown" for row in listeners)

        registered = key_listeners()
        for _ in range(12):
            trigger = button(p, "Command palette")
            trigger.focus()
            start = time.perf_counter()
            p.keyboard.press("Control+k")
            expect(field).to_be_focused()
            durations.append((time.perf_counter() - start) * 1000)
            p.keyboard.press("Escape")
            expect(trigger).to_be_focused()
        cdp.send("HeapProfiler.collectGarbage")
        after = cdp.send("Memory.getDOMCounters")
        heap_after = cdp.send("Runtime.getHeapUsage")["usedSize"]
        assert key_listeners() == registered
        count = len(requests)
        p.wait_for_timeout(350)
        assert len(requests) == count
        dialog, field = launch(p)
        with p.expect_response(
            lambda r: (
                r.url.endswith("/palette-search")
                and r.request.post_data_json["term"] == "benchmark"
            )
        ) as result:
            start = time.perf_counter()
            field.fill("bench")
            field.fill("benchmark")
        elapsed = (time.perf_counter() - start) * 1000
        assert result.value.ok and requests.count("benchmark") == 1 and "bench" not in requests
        navigation_start = time.perf_counter()
        field.fill("settings")
        field.press("ArrowDown")
        expect(dialog.locator(".launcher-result").first).to_be_focused()
        navigation_ms = (time.perf_counter() - navigation_start) * 1000
        assert after["jsEventListeners"] <= before["jsEventListeners"] + 3
        with capsys.disabled():
            print(
                f"Palette focus navigation {navigation_ms:.1f} ms; JS heap {heap_before} -> {heap_after} bytes"
            )
            print(
                f"Palette open median {median(durations):.1f} ms; debounced resource result {elapsed:.1f} ms; listeners {before['jsEventListeners']} -> {after['jsEventListeners']}"
            )
        assert not mutations
        app.state.sessions.until = 0
        field.fill("expire")
        expect(p.get_by_label("Pairing code")).to_be_visible()
        assert key_listeners() < registered
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        dialog, _ = launch(p)
        expect(dialog.get_by_role("region", name="Recent commands")).to_have_count(0)


def test_viewports_and_native_zoom(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    app = create_app(workspace=docs)
    assets = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"
    app.mount("/", StaticFiles(directory=assets, html=True))
    with serve(app) as origin, sync_playwright() as pw:
        profile = pw.chromium.launch_persistent_context(
            user_data_dir=tmp_path / "profile",
            channel="chrome",
            no_viewport=True,
            args=[
                "--window-size=1366,768",
                "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
            ],
        )
        try:
            p = profile.pages[0]
            p.goto(origin)
            p.get_by_label("Pairing code").fill(app.state.sessions.code)
            button(p, "Open workspace").click()
            ratio = p.evaluate("devicePixelRatio")
            settings = profile.new_page()
            settings.goto("chrome://settings/appearance")
            settings.evaluate(
                "new Promise(resolve=>chrome.settingsPrivate.setDefaultZoom(2,resolve))"
            )
            p.bring_to_front()
            p.wait_for_function("expected=>devicePixelRatio>=expected", arg=ratio * 1.99)

            def check():
                dialog, field = launch(p, "Diagnostics")
                assert dialog.evaluate(
                    "e=>e.getBoundingClientRect().right<=innerWidth && e.getBoundingClientRect().left>=0"
                )
                field.press("ArrowDown")
                p.keyboard.press("Enter")
                expect(p.get_by_role("heading", name="Diagnostics", exact=True)).to_be_visible()

            check()
            settings.evaluate(
                "new Promise(resolve=>chrome.settingsPrivate.setDefaultZoom(1,resolve))"
            )
            p.wait_for_function("expected=>devicePixelRatio<=expected", arg=ratio * 1.01)
            p.emulate_media(reduced_motion="reduce")
            for width, height in [
                (320, 640),
                (360, 800),
                (390, 844),
                (768, 1024),
                (1024, 768),
                (1280, 720),
                (1366, 768),
                (1536, 864),
                (1920, 1080),
            ]:
                p.set_viewport_size({"width": width, "height": height})
                check()
        finally:
            profile.close()
