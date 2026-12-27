"""Targeted checks for the owner's original Task Manager acceptance checklist."""

import time
from urllib.parse import urlsplit
from uuid import uuid4

from phase2 import desktop, new_chat
from phase705 import button, fixture, watch
from phase706 import actions, files, index
from phase708 import open_tasks
from playwright.sync_api import expect

from nanobot.session import run_store


def test_workspace_order_filters_launcher_and_keyboard(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as page:
        ids = []
        for title in ("River", "Hill"):
            new_chat(page, title)
            ids.append(page.get_by_label("Conversation", exact=True).input_value())
        store = app.state.history
        times = []
        for number in range(23):
            rid = store.begin(ids[number % 2], "Synthetic task")
            status = "failed" if number in (4, 7) else "completed"
            store.finish(rid, status)
            times.append(1700000000 + number * 86400)
            with store.tx(True) as db:
                db.execute("UPDATE run SET created=? WHERE id=?", (times[-1], rid))
        labels = page.evaluate("dates=>dates.map(t=>new Date(t*1000).toLocaleString())", times)
        button(page, "Application launcher").click()
        launcher = page.get_by_role("dialog", name="Application launcher")
        launcher.locator("input").fill("Tasks")
        page.keyboard.press("Enter")
        view = page.get_by_role("main", name="Tasks")
        button(view, "Browse workspace history").click()
        history = view.get_by_role("region", name="Workspace task history")
        timestamps = history.locator("li time")
        expect(timestamps).to_have_text(labels[::-1][:20])
        expect(history.locator("li strong").first).to_have_text("River")
        expect(history.locator("li strong").nth(1)).to_have_text("Hill")
        history.get_by_label("Sort task history").select_option("oldest")
        expect(timestamps).to_have_text(labels[:20])
        button(history, "Next history page").click()
        expect(timestamps).to_have_text(labels[20:])
        history.get_by_label("Sort task history").select_option("newest")
        expect(timestamps).to_have_text(labels[::-1][:20])
        history.get_by_label("Execution status").select_option("failed")
        expect(timestamps).to_have_text([labels[7], labels[4]])
        history.get_by_label("Conversation filter").select_option(ids[0])
        expect(timestamps).to_have_text([labels[4]])
        history.get_by_label("Search history").fill("River")
        expect(timestamps).to_have_text([labels[4]])
        button(page, "Minimize Tasks").click()
        button(page, "Restore Tasks").click()
        expect(timestamps).to_have_text([labels[4]])
        expect(history.get_by_label("Search history")).to_have_value("River")
        history.locator("li button").focus()
        page.keyboard.press("Enter")
        expect(view.locator(".run-state")).to_contain_text("failed")
        button(view, "Open conversation").click()
        expect(page.get_by_label("Conversation", exact=True)).to_have_value(ids[0])
        assert not calls


def test_minimized_live_progress_and_paired_task_handoff(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as first:
        new_chat(first, "Task handoff")
        cid = first.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        rid = run_store.admit(
            store,
            cid,
            str(uuid4()),
            {"prompt": "Fixture"},
            4,
            time.time() + 120,
            "fixture",
            "fixture",
        )[0]
        view = open_tasks(first)
        expect(view.locator(".run-state")).to_contain_text("queued")
        assert run_store.move(store, rid, "running")
        expect(view.locator(".run-state")).to_contain_text("running")
        view.get_by_text("Execution details", exact=True).click()
        run_store.event(store, rid, "provider_started")
        expect(view.locator(".task-events")).to_contain_text("provider started")
        reads = []
        first.on(
            "request",
            lambda req: reads.append(req.url) if "/runs" in urlsplit(req.url).path else None,
        )
        button(first, "Minimize Tasks").click()
        expect(button(first, "Restore Tasks")).to_be_visible()
        before = len(reads)
        run_store.event(store, rid, "tool_started")
        first.wait_for_timeout(900)
        assert len(reads) == before
        button(first, "Restore Tasks").click()
        expect(view.locator(".task-events")).to_contain_text("tool started")
        expect(view.locator(".execution")).to_contain_text(rid)
        second = first.context.new_page()
        try:
            second.goto(first.url)
            second.get_by_label("Pairing code").fill(app.state.sessions.code)
            button(second, "Open workspace").click()
            other = open_tasks(second)
            other.get_by_label("Task conversation").select_option(cid)
            expect(other.locator(".run-state")).to_contain_text("running")
            other.get_by_text("Execution details", exact=True).click()
            expect(other.locator(".execution")).to_contain_text(rid)
            expect(first.get_by_label("Pairing code")).to_be_visible()
            assert first.locator(".task-events:visible").count() == 0
            assert len(store.export(cid)["runs"]) == 1 and not calls
        finally:
            second.close()


def test_file_document_run_monitored_without_redispatch(tmp_path):
    docs, app, _ = fixture(tmp_path)
    document = docs / "plan.md"
    document.write_text("The Atlas audit deadline is Friday.", encoding="utf8")
    with desktop(app) as page:
        _, submissions = watch(page)
        new_chat(page, "Atlas review")
        cid = page.get_by_label("Conversation", exact=True).input_value()
        button(open_tasks(page), "Browse workspace history").click()
        explorer = files(page)
        index(explorer, document.name)
        button(actions(explorer, document.name), "Ask AI").click()
        assert not submissions
        entry = page.get_by_label("Message", exact=True)
        entry.fill("What is the Atlas audit deadline?")
        entry.press("Enter")
        expect(page.locator(".run-details .citation-link").first).to_contain_text("plan.md")
        rid = app.state.history.export(cid)["runs"][0]["id"]
        page.get_by_text("Execution details", exact=True).click()
        button(page, "Monitor this run").click()
        view = page.get_by_role("main", name="Tasks")
        expect(view.locator(".run-state")).to_contain_text("completed")
        assert not button(view, "Cancel run").count()
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(rid)
        button(view, "View run transcript").click()
        expect(view.get_by_role("region", name="Selected run transcript")).to_contain_text("Friday")
        button(view, "Open conversation").click()
        page.locator(".run-details .citation-link").first.click()
        button(page, "Open document").click()
        expect(explorer.locator("[data-cited=true]").last).to_contain_text("Friday")
        assert len(submissions) == 1 and submissions[0]["document"] == document.name
        assert [r["id"] for r in app.state.history.export(cid)["runs"]] == [rid]
