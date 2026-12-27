"""Onboarding and notification workflows on a paired synthetic desktop."""

import time
from statistics import median

from phase2 import create_app, desktop
from phase705 import button
from playwright.sync_api import expect


def test_desktop_measurements(tmp_path, capsys):
    app = create_app(workspace=tmp_path)
    with desktop(app) as page:
        expect(page.get_by_text("Connected", exact=True)).to_be_visible()
        cdp = page.context.new_cdp_session(page)
        cdp.send("Performance.enable")

        def metrics():
            return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}

        def heap():
            cdp.send("HeapProfiler.collectGarbage")
            return cdp.send("Runtime.getHeapUsage")["usedSize"]

        initial = heap()
        requests = []
        page.on("request", lambda req: requests.append(req.method))
        start = metrics()
        page.wait_for_timeout(16000)
        end = metrics()
        with capsys.disabled():
            print(
                "Desktop sample",
                {
                    "load_ms": page.evaluate(
                        "performance.getEntriesByType('navigation')[0].loadEventEnd"
                    ),
                    "heap_bytes": initial,
                    "idle_requests": len(requests),
                    "renderer_task_ms_16s": round(
                        1000 * (end["TaskDuration"] - start["TaskDuration"]), 2
                    ),
                },
            )
        # Measure ordinary unattended delivery on the existing 15-second heartbeat.
        cid = app.state.history.create("Sample")
        run = app.state.history.begin(cid, "PRIVATE timing fixture")
        app.state.history.finish(run, "completed")
        since = time.perf_counter()
        expect(page.get_by_title("Notification Center")).to_have_accessible_name(
            "Notification Center, 1 unread", timeout=20000
        )
        with capsys.disabled():
            print("Unattended delivery ms", round(1000 * (time.perf_counter() - since), 2))


def center(page):
    trigger = page.get_by_title("Notification Center", exact=True)
    trigger.click()
    dialog = page.get_by_role("dialog", name="Notification Center")
    expect(dialog).to_be_visible()
    return dialog


def refresh(page):
    with page.expect_response(lambda r: "/health?" in r.url):
        page.evaluate("window.dispatchEvent(new Event('online'))")


def repair(page, app):
    page.get_by_label("Pairing code").fill(app.state.sessions.code)
    button(page, "Open workspace").click()
    expect(page.get_by_text("Connected", exact=True)).to_be_visible()


def test_guide_and_editable_draft(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        writes = []
        p.on("request", lambda req: writes.append(req.url) if req.method != "GET" else None)
        expect(p.get_by_role("complementary", name="Welcome to LLM OS")).to_be_visible()
        button(p, "Skip guide").click()
        button(p, "Getting started").click()
        dlg = p.get_by_role("dialog", name="Getting started")
        expect(dlg).to_contain_text(tmp_path.name)
        expect(dlg).to_contain_text("Local read-only profile")
        button(dlg, "Next step").click()
        expect(dlg).to_contain_text("Model unavailable")
        button(dlg, "Skip for now").click()
        p.reload()
        expect(p.get_by_text("Pairing required.", exact=False)).to_be_visible()
        repair(p, app)
        expect(button(p, "Start workspace guide")).to_have_count(0)
        button(p, "Getting started").click()
        expect(dlg).to_contain_text("Step 2 of 3")
        button(dlg, "Inspect AI models").click()
        expect(p.get_by_role("heading", name="AI models", exact=True)).to_be_visible()
        button(p, "Getting started").click()
        button(dlg, "Next step").click()
        for label, target in [
            ("Explore workspace files", "Files"),
            ("Monitor tasks", "Tasks"),
            ("Review approvals", "Approvals"),
            ("Manage saved memory", "Memory"),
            ("Inspect application settings", "Settings"),
        ]:
            button(dlg, label).click()
            expect(p.get_by_role("main", name=target, exact=True)).to_be_visible()
            button(p, "Getting started").click()
        button(dlg, "Explore commands").click()
        expect(p.get_by_role("dialog", name="Application launcher")).to_be_visible()
        p.keyboard.press("Escape")
        button(p, "Getting started").click()
        button(dlg, "Prepare an example draft").click()
        p.get_by_label("Conversation title").fill("Synthetic guide")
        button(p, "Create chat").click()
        message = p.get_by_label("Message", exact=True)
        expect(message).to_have_value("What can I learn from the documents I select?")
        message.fill("My edited question")
        expect(message).to_have_value("My edited question")
        button(p, "Getting started").click()
        button(dlg, "Finish guide").click()
        expect(dlg).to_have_count(0)
        button(p, "Getting started").click()
        expect(dlg).to_contain_text("Step 1 of 3")
        p.keyboard.press("Escape")
        assert not [
            url
            for url in writes
            if url.split("/")[-1] not in {"session", "conversations", "palette-search"}
        ]
        assert not app.state.enabled and not app.state.approvals


def test_runs_links_and_session_privacy(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        dlg = center(p)
        expect(dlg).to_contain_text("No notifications")
        p.keyboard.press("Escape")
        expect(p.get_by_title("Notification Center")).to_be_focused()
        history = app.state.history
        cid = history.create("PRIVATE title")
        ids = {}
        for state in ("completed", "failed", "cancelled"):
            rid = history.begin(cid, "PRIVATE question")
            history.finish(rid, state)
            ids[state] = rid
        refresh(p)
        dlg = center(p)
        expect(dlg.locator("li")).to_have_count(3)
        expect(dlg).to_contain_text("3 unread")
        assert "PRIVATE" not in dlg.inner_text()
        row = dlg.locator("li").filter(has_text="Task failed")
        button(row, "Mark as read").click()
        expect(dlg).to_contain_text("2 unread")
        button(row, "Mark as unread").click()
        button(row, "Open task").click()
        expect(p.locator(".run-state")).to_contain_text("failed")
        dlg = center(p)
        button(dlg.locator("li").filter(has_text="Task completed"), "Open conversation").click()
        expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
        dlg = center(p)
        button(dlg.locator("li").filter(has_text="Task cancelled"), "Dismiss").click()
        refresh(p)
        expect(dlg.locator("li")).to_have_count(2)
        history.change(cid)
        button(dlg.locator("li").first, "Open task").click()
        expect(dlg.get_by_role("alert")).to_contain_text("Resource unavailable")
        expect(button(dlg, "Mark all as read")).to_be_disabled()
        button(dlg.locator("li").first, "Mark as unread").click()
        button(dlg, "Mark all as read").click()
        button(dlg, "Clear read history").click()
        expect(dlg).to_contain_text("No notifications")
        other_cid = history.create("Retained conversation")
        kept = history.begin(other_cid, "Retained run")
        history.finish(kept, "completed")
        refresh(p)
        expect(dlg.locator("li")).to_have_count(1)
        second = p.context.new_page()
        second.goto(p.url)
        repair(second, app)
        other = center(second)
        expect(other).to_contain_text("No notifications")
        second.close()
        p.bring_to_front()
        p.evaluate("window.dispatchEvent(new Event('online'))")
        expect(p.get_by_label("Pairing code")).to_be_visible()
        expect(p.get_by_text("Session expired or replaced.", exact=False)).to_be_visible()
        assert not p.get_by_title("Notification Center").count()
        assert [r["id"] for r in history.export(other_cid)["runs"]] == [kept]


def test_loss_recovery_and_authority(tmp_path):
    from phase711 import api

    app = create_app(rehearsal=True)
    with desktop(app) as p:
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        for _ in range(2):
            p.route("**/health?*", lambda route: route.abort())
            p.evaluate("window.dispatchEvent(new Event('offline'))")
            expect(p.get_by_text("Connection interrupted", exact=True)).to_be_visible()
            p.evaluate("window.dispatchEvent(new Event('offline'))")
            p.wait_for_timeout(100)
            p.unroute("**/health?*")
            refresh(p)
            expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        row = api(
            p,
            app,
            "actions",
            {"operation": "create", "target": "private.txt", "content": "PRIVATE material"},
        )
        refresh(p)
        dlg = center(p)
        expect(dlg.locator("strong", has_text="Backend disconnected")).to_have_count(2)
        expect(dlg.locator("strong", has_text="Backend reconnected")).to_have_count(2)
        notice = dlg.locator("li").filter(has_text="Approval required")
        expect(notice).to_have_count(1)
        assert "private.txt" not in dlg.inner_text() and row["approval"] not in dlg.inner_html()
        button(notice, "Open approval").click()
        expect(button(p, "Approve")).to_be_visible()
        assert row["run"] in app.state.approvals
        button(p, "Close").click()
        dlg = center(p)
        button(notice, "Dismiss").click()
        refresh(p)
        expect(notice).to_have_count(0)
        assert (
            row["run"] in app.state.approvals and not (app.state.workspace / "private.txt").exists()
        )
        p.keyboard.press("Escape")
        button(p, "Review pending change").click()
        button(p, "Reject").click()
        expect(p.get_by_role("dialog")).to_contain_text("Request rejected")
        button(p, "Close").click()
        refresh(p)
        expect(center(p)).to_contain_text("Approval rejected")


def test_inventory_readiness_and_settings_feedback(tmp_path):
    import httpx
    from phase710 import configured

    app, config, _ = configured(tmp_path)
    responses = {"fail": True, "models": []}

    def metadata(request):
        assert request.url.path in {"/api/tags", "/api/ps"}
        return (
            httpx.Response(503)
            if responses["fail"]
            else httpx.Response(200, json={"models": responses["models"]})
        )

    app.state.inventory_client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(metadata))
    with desktop(app) as p:
        button(p, "Getting started").click()
        dlg = p.get_by_role("dialog", name="Getting started")
        expect(dlg).to_contain_text("Configured profile")
        button(dlg, "Next step").click()
        button(dlg, "Check Ollama inventory").click()
        expect(dlg.get_by_role("alert")).to_contain_text("Ollama inventory unavailable")
        responses["fail"] = False
        button(dlg, "Check Ollama inventory").click()
        expect(dlg).to_contain_text("No installed models")
        responses["models"] = [{"name": "synthetic:1b"}]
        button(dlg, "Check Ollama inventory").click()
        expect(dlg).to_contain_text("1 installed · 1 loaded")
        button(dlg, "Inspect AI models").click()
        field = p.get_by_label("Temperature", exact=True)
        field.fill("0.6")
        button(p, "Save").click()
        expect(p.get_by_text("Configuration saved.", exact=True)).to_be_visible()
        button(p, "Hot Reload").click()
        expect(p.get_by_text("Saved settings applied.", exact=True)).to_be_visible()
        # Make the saved revision obsolete using the synthetic configuration service.
        from phase2 import load_config, save_config

        next_config = load_config(config, strict=True)
        next_config.agents.defaults.max_tokens += 1
        save_config(next_config, config)
        button(p, "Hot Reload").click()
        expect(p.get_by_text("Settings changed.", exact=False)).to_be_visible()
        dlg = center(p)
        for title in [
            "Ollama unavailable",
            "Ollama reachable",
            "Settings saved",
            "Settings reload succeeded",
            "Settings reload failed",
        ]:
            expect(dlg.locator("strong", has_text=title)).to_have_count(1)
        button(dlg.locator("li").filter(has_text="Settings saved"), "Open settings").click()
        expect(p.get_by_role("heading", name="AI models", exact=True)).to_be_visible()
        app.state.provider_failed = True
        refresh(p)
        expect(center(p)).to_contain_text("Model unavailable")
        p.keyboard.press("Escape")
        app.state.provider_failed = False
        refresh(p)
        expect(center(p)).to_contain_text("Model routing available")


def test_index_outcomes_stale_source_and_missing_workspace(tmp_path):
    from phase706 import actions, files, index

    root = tmp_path / "docs"
    root.mkdir()
    document = root / "private-filename.md"
    document.write_text("PRIVATE content")
    gone = root / "gone.txt"
    gone.write_text("temporary")
    app = create_app(workspace=root, history_directory=tmp_path / "history")
    with desktop(app) as p:
        view = files(p)
        index(view, document.name)
        dlg = center(p)
        expect(dlg).to_contain_text("Document indexing completed")
        assert (
            "private-filename" not in dlg.inner_text() and "PRIVATE content" not in dlg.inner_text()
        )
        button(dlg, "Open document").click()
        expect(view.locator(".source-line")).to_have_text("PRIVATE content")
        button(view, "Parent").click()
        dialog = actions(view, gone.name)
        gone.unlink()
        button(dialog, "Index document").click()
        expect(dialog.get_by_role("button", name="Index document")).to_be_enabled()
        p.keyboard.press("Escape")
        expect(center(p)).to_contain_text("Document indexing failed")
        p.keyboard.press("Escape")
        document.write_text("Changed source")
        view.get_by_label("Search scope").select_option("index")
        expect(view.get_by_title(document.name, exact=True)).to_contain_text("outdated")
        expect(center(p)).to_contain_text("Source version unavailable")
        p.keyboard.press("Escape")
        dialog = actions(view, document.name)
        button(dialog, "Refresh index").click()
        expect(dialog).not_to_be_visible()
        document.write_text("Changed again")
        button(view, "Refresh").click()
        expect(view.get_by_title(document.name, exact=True)).to_contain_text("outdated")
        dlg = center(p)
        stale = dlg.locator("li").filter(has_text="Source version unavailable")
        expect(stale).to_have_count(2)
        button(stale.first, "Dismiss").click()
        expect(stale).to_have_count(1)
        p.keyboard.press("Escape")
        root.rename(tmp_path / "moved")
        refresh(p)
        expect(center(p)).to_contain_text("Workspace unavailable")
        p.keyboard.press("Escape")
        button(p, "Getting started").click()
        expect(p.get_by_role("dialog", name="Getting started")).to_contain_text(
            "Workspace unavailable"
        )


def test_notification_workload(tmp_path, capsys):
    from uuid import uuid4

    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        db = app.state.history
        cid = db.create("PRIVATE synthetic history")
        cdp = p.context.new_cdp_session(p)

        def sample():
            cdp.send("HeapProfiler.collectGarbage")
            return (
                cdp.send("Runtime.getHeapUsage")["usedSize"],
                cdp.send("Memory.getDOMCounters")["jsEventListeners"],
            )

        dlg = center(p)
        button(dlg, "Close notifications").click()
        initial = sample()
        window_id = cdp.send("Runtime.evaluate", {"expression": "window"})["result"]["objectId"]

        def online_listeners():
            return sum(
                listener["type"] == "online"
                for listener in cdp.send("DOMDebugger.getEventListeners", {"objectId": window_id})[
                    "listeners"
                ]
            )

        registered = online_listeners()
        batches = []
        last = 0
        for batch in range(16):
            with db.tx(True) as conn:
                for _ in range(64):
                    rid = uuid4().hex
                    conn.execute(
                        "INSERT INTO run(id,conversation,status,created) VALUES(?,?,'running',?)",
                        (rid, cid, time.time()),
                    )
                    conn.execute("UPDATE run SET status='completed' WHERE id=?", (rid,))
            at = time.perf_counter()
            refresh(p)
            p.wait_for_function("document.querySelector('.notice-button').textContent==='64'")
            batches.append(1000 * (time.perf_counter() - at))
            # Wait for this batch's cursor, including when the indicator already shows 64.
            with p.expect_request(lambda r: f"notices_after={(batch + 1) * 64}" in r.url):
                refresh(p)
            last += 64
        assert last == 1024
        opens = []
        plateau = None
        for cycle in range(20):
            at = time.perf_counter()
            dlg = center(p)
            opens.append(1000 * (time.perf_counter() - at))
            expect(dlg.locator("li")).to_have_count(64)
            button(dlg, "Close notifications").click()
            if cycle == 9:
                plateau = sample()
        after = sample()
        assert online_listeners() == registered
        assert after[1] <= plateau[1] + 4
        dlg = center(p)
        button(dlg, "Mark all as read").click()
        button(dlg, "Clear read history").click()
        refresh(p)
        expect(dlg).to_contain_text("No notifications")
        with capsys.disabled():
            print(
                "1024 transitions",
                {
                    "batch_ms_median": round(median(batches), 2),
                    "center_ms_median": round(median(opens), 2),
                    "heap_and_listeners_before": initial,
                    "after_10": plateau,
                    "after_20": after,
                },
            )
        p.keyboard.press("Escape")
        app.state.sessions.until = 0
        refresh(p)
        expect(p.get_by_label("Pairing code")).to_be_visible()
        assert online_listeners() < registered
        with capsys.disabled():
            print("Expired desktop heap and listeners", sample())
        requests = []
        p.on("request", lambda r: requests.append(r.url))
        p.evaluate("window.dispatchEvent(new Event('online'))")
        p.wait_for_timeout(15500)
        assert not requests


def test_keyboard_zoom_and_themes(tmp_path):
    from pathlib import Path

    from fastapi.staticfiles import StaticFiles
    from phase2 import serve
    from playwright.sync_api import sync_playwright

    app = create_app(workspace=tmp_path / "docs", history_directory=tmp_path / "db")
    (tmp_path / "docs").mkdir()
    app.mount(
        "/",
        StaticFiles(
            directory=Path(__file__).resolve().parents[3] / "os_frontend" / "dist", html=True
        ),
    )
    with serve(app) as origin, sync_playwright() as pw:
        browser = pw.chromium.launch_persistent_context(
            tmp_path / "profile",
            channel="chrome",
            no_viewport=True,
            args=[
                "--window-size=1366,768",
                "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
            ],
        )
        try:
            p = browser.pages[0]
            p.goto(origin)
            repair(p, app)
            p.emulate_media(reduced_motion="reduce")
            cid = app.state.history.create("Zoom fixture")
            run = app.state.history.begin(cid, "Zoom sample")
            app.state.history.finish(run, "completed")
            refresh(p)

            def check():
                trigger = p.get_by_title("Notification Center")
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), p.evaluate("""() => ({
                    width:innerWidth, total:document.documentElement.scrollWidth,
                    header:[...document.querySelector('.workspace-header').children].map(e=>[e.tagName,e.className,Math.round(e.getBoundingClientRect().width),Math.round(e.getBoundingClientRect().right)]),
                    overflow:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.className]).slice(0,12)
                })""")
                trigger.focus()
                p.keyboard.press("Enter")
                dlg = p.get_by_role("dialog", name="Notification Center")
                expect(dlg).to_be_visible()
                assert dlg.evaluate(
                    "e=>e.getBoundingClientRect().left>=0 && e.getBoundingClientRect().right<=innerWidth && e.scrollWidth<=e.clientWidth+1"
                )
                read_toggle = dlg.get_by_role("button", name="Mark as read", exact=True)
                read_toggle.focus()
                p.keyboard.press("Enter")
                button(dlg, "Mark as unread").click()
                p.keyboard.press("Escape")
                expect(trigger).to_be_focused()
                dlg = center(p)
                button(dlg, "Open getting started").click()
                guide = p.get_by_role("dialog", name="Getting started")
                expect(guide).to_be_visible()
                assert guide.evaluate(
                    "e=>e.getBoundingClientRect().right<=innerWidth && e.scrollWidth<=e.clientWidth+1"
                )
                p.keyboard.press("Escape")
                expect(trigger).to_be_focused()

            ratio = p.evaluate("devicePixelRatio")
            settings = browser.new_page()
            settings.goto("chrome://settings/appearance")
            settings.evaluate("new Promise(done=>chrome.settingsPrivate.setDefaultZoom(2,done))")
            p.bring_to_front()
            p.wait_for_function("r=>devicePixelRatio>=1.99*r", arg=ratio)
            check()
            settings.evaluate("new Promise(done=>chrome.settingsPrivate.setDefaultZoom(1,done))")
            p.wait_for_function("r=>devicePixelRatio<=1.01*r", arg=ratio)
            for width, height in [(320, 640), (390, 844), (768, 1024), (1366, 768)]:
                p.set_viewport_size({"width": width, "height": height})
                for theme in ("light", "dark"):
                    p.emulate_media(color_scheme=theme)
                    check()
        finally:
            browser.close()


def test_pairing_retry_and_expired_code(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        p.reload()
        field = p.get_by_label("Pairing code")
        p.route("**/session", lambda route: route.abort())
        field.fill("offline-synthetic-code")
        button(p, "Open workspace").click()
        expect(p.get_by_role("alert")).to_contain_text("Backend disconnected")
        expect(field).to_have_value("")
        p.unroute("**/session")
        field.fill("incorrect-synthetic-code")
        button(p, "Open workspace").click()
        expect(p.get_by_role("alert")).to_contain_text("Pairing failed")
        app.state.sessions.pair_until = 0
        field.fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        expect(field).to_have_value("")
        expect(p.get_by_role("alert")).to_contain_text("Pairing failed")
        app.state.sessions.issue_code()
        repair(p, app)
        storage = p.evaluate("JSON.stringify([localStorage,sessionStorage])")
        assert app.state.sessions.token not in storage and app.state.sessions.code not in storage
        assert "synthetic-code" not in storage


def test_session_expires_during_notification_navigation(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        expect(p.get_by_text("Connected", exact=True)).to_be_visible()
        cid = app.state.history.create("Private held record")
        rid = app.state.history.begin(cid, "Private held prompt")
        app.state.history.finish(rid, "completed")
        refresh(p)
        dlg = center(p)
        held = []
        p.route("**/task-history?run_id=*", lambda route: held.append(route))
        with p.expect_request(lambda r: "/task-history?run_id=" in r.url):
            button(dlg, "Open task").click()
        p.wait_for_timeout(50)
        assert len(held) == 1
        app.state.sessions.until = 0
        held[0].continue_()
        expect(p.get_by_label("Pairing code")).to_be_visible()
        expect(dlg).to_have_count(0)
        repair(p, app)
        expect(center(p)).to_contain_text("No notifications")
        assert len(app.state.history.export(cid)["runs"]) == 1
