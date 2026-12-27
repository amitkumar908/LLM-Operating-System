"""Production Task Manager with a paired loopback server and synthetic run history."""

import time
from urllib.parse import urlsplit
from uuid import uuid4

from phase2 import create_app, desktop, new_chat
from phase705 import button, fixture, watch
from playwright.sync_api import expect


def open_tasks(p):
    button(p, "Tasks").click()
    return p.get_by_role("main", name="Tasks")


def test_history_lookup_transcript_and_isolation(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        view = open_tasks(p)
        expect(view.get_by_text("Select a saved conversation to inspect its runs.")).to_be_visible()
        new_chat(p, "Survey")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        view = open_tasks(p)
        expect(view.get_by_text("No saved runs on this page.")).to_be_visible()
        store = app.state.history
        original_key = str(uuid4())
        ids = []
        for i in range(23):
            rid = store.begin(cid, f"Question {i}", original_key if i == 0 else str(uuid4()))
            store.finish(rid, "completed", [{"role": "assistant", "content": f"Answer {i}"}])
            ids.append(rid)
        button(view, "Refresh tasks").click()
        expect(view.locator(".task-list li")).to_have_count(20)
        button(view, "Older runs").click()
        expect(view.locator(".task-list li")).to_have_count(3)
        view.locator(".task-list button").last.focus()
        p.keyboard.press("Enter")
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(ids[0])
        button(view, "View run transcript").click()
        transcript = view.get_by_role("region", name="Selected run transcript")
        expect(transcript).to_contain_text("Answer 0")
        assert "Answer 22" not in transcript.inner_text()
        button(view, "Newer runs").click()
        expect(view.locator(".task-list li")).to_have_count(20)
        view.get_by_text("Recover by request ID").click()
        key = view.get_by_label("Client request ID", exact=True)
        key.fill("invalid")
        button(view, "Find accepted run").click()
        expect(view.get_by_text("Enter a valid client request UUID.")).to_be_visible()
        key.fill(str(uuid4()))
        button(view, "Find accepted run").click()
        expect(
            view.get_by_text("No accepted run with this request ID in this conversation.")
        ).to_be_visible()
        key.fill(original_key)
        button(view, "Find accepted run").click()
        expect(view.get_by_text("Found the accepted run.")).to_be_visible()
        if view.locator(".execution").get_attribute("open") is None:
            view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(original_key)
        p.reload()
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        view = open_tasks(p)
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(ids[0])
        new_chat(p, "Other notebook")
        view = open_tasks(p)
        expect(view.get_by_text("No saved runs on this page.")).to_be_visible()
        view.get_by_text("Recover by request ID").click()
        view.get_by_label("Client request ID", exact=True).fill(original_key)
        button(view, "Find accepted run").click()
        expect(
            view.get_by_text("No accepted run with this request ID in this conversation.")
        ).to_be_visible()
        view.get_by_label("Task conversation").select_option(cid)
        expect(view.locator(".run-state")).to_contain_text("completed")
        p.set_viewport_size({"width": 360, "height": 800})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        button(view, "Open conversation").click()
        expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
        assert not calls


def test_live_watcher_disconnect_cancellation_and_hidden_views(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        _, submissions = watch(p)
        requests = []
        p.on(
            "request",
            lambda req: (
                requests.append((req.method, urlsplit(req.url).path))
                if "/runs/" in req.url
                else None
            ),
        )
        new_chat(p, "Monitor")
        entry = p.get_by_label("Message", exact=True)
        entry.fill("Hold for review")
        entry.press("Enter")
        expect(p.locator(".run-state")).to_contain_text("running")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        p.get_by_text("Execution details", exact=True).click()
        button(p, "Monitor this run").click()
        view = p.get_by_role("main", name="Tasks")
        expect(view.locator(".run-state")).to_contain_text("running")
        rid = app.state.history.export(cid)["runs"][0]["id"]
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".task-events")).to_contain_text("running")
        button(p, "Files").click()
        p.wait_for_timeout(250)
        n = len(requests)
        p.wait_for_timeout(900)
        assert len(requests) == n
        view = open_tasks(p)
        expect(view.locator(".run-state")).to_contain_text("running")
        p.evaluate(
            "Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))"
        )
        p.wait_for_timeout(250)
        n = len(requests)
        p.wait_for_timeout(900)
        assert len(requests) == n
        p.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        p.context.set_offline(True)
        expect(view.get_by_text("Connection interrupted", exact=False).first).to_be_visible()
        p.context.set_offline(False)
        expect(button(view, "Cancel run")).to_be_enabled(timeout=12000)

        # Drop the response after the real service has received the cancellation.
        def lose_response(route):
            response = route.fetch()
            assert response.ok
            response.dispose()
            route.abort()

        p.route("**/runs/*/cancel", lose_response)
        button(view, "Cancel run").click()
        expect(view.locator(".run-state")).to_contain_text("cancelled")
        assert requests.count(("POST", "/runs/" + rid + "/cancel")) == 1
        assert len(submissions) == len(calls) == 1
        button(view, "Open conversation").click()
        expect(p.locator(".run-state")).to_contain_text("cancelled")


def test_terminal_cursor_drain_and_bounded_display(tmp_path):
    _, app, _ = fixture(tmp_path)
    with desktop(app) as p:
        new_chat(p, "Events")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        rid = store.begin(cid, "Synthetic event stream")
        with store.tx(True) as db:
            db.executemany(
                "INSERT INTO run_event(run,kind,at) VALUES(?,?,?)",
                [(rid, "provider_started", time.time()) for _ in range(235)],
            )
        store.finish(rid, "failed", error="timeout")
        event_urls = []
        previous = []

        def overlap(route):
            response = route.fetch()
            data = response.json()
            if previous and len(data) == 100:
                data = [previous[-1], *data[:-1]]
            previous[:] = data
            route.fulfill(response=response, json=data)
            response.dispose()

        p.route("**/events?*", overlap)
        p.on(
            "request",
            lambda req: (
                event_urls.append(req.url) if req.url.split("?")[0].endswith("/events") else None
            ),
        )
        view = open_tasks(p)
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".task-events li")).to_have_count(200)
        expect(view.get_by_text("36 earlier events omitted", exact=False)).to_be_visible()
        seq = view.locator(".task-events li").evaluate_all(
            "rows=>rows.map(r=>Number(r.dataset.sequence))"
        )
        assert seq == sorted(set(seq))
        expect(view.locator(".run-state")).to_contain_text("failed")
        assert button(view, "Cancel run").count() == 0
        assert len(event_urls) >= 3
        n = len(event_urls)
        p.wait_for_timeout(850)
        assert len(event_urls) == n


def test_recorded_lifecycle_states(tmp_path):
    from nanobot.session import run_store

    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        new_chat(p, "Lifecycle")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        view = open_tasks(p)
        expect(view.get_by_text("No saved runs on this page.")).to_be_visible()

        def admit():
            return run_store.admit(
                store,
                cid,
                str(uuid4()),
                {"prompt": "Synthetic lifecycle"},
                4,
                time.time() + 120,
                "fixture",
                "fixture",
            )[0]

        rid = admit()
        button(view, "Refresh tasks").click()
        state = view.locator(".run-state")
        expect(state).to_contain_text("queued")
        run_store.move(store, rid, "running")
        expect(state).to_contain_text("running")
        run_store.move(store, rid, "cancelling")
        expect(state).to_contain_text("cancelling")
        assert not button(view, "Cancel run").count()
        run_store.move(store, rid, "uncertain")
        expect(state).to_contain_text("uncertain")
        expect(
            view.get_by_text("Inspect the workspace before retrying.", exact=False)
        ).to_be_visible()
        for transitions in (["awaiting_approval", "rejected"], ["running", "interrupted"]):
            rid = admit()
            button(view, "Refresh tasks").click()
            expect(view.locator(".task-list li").first).to_contain_text("queued")
            view.locator(".task-list button").first.click()
            expect(state).to_contain_text("queued")
            for status in transitions:
                assert run_store.move(store, rid, status)
                expect(state).to_contain_text(status.replace("_", " "))
            assert not button(view, "Cancel run").count()
        assert not calls


def test_reopened_workspace_recovers_selected_receipt_without_execution(tmp_path):
    from nanobot.session import run_store

    docs, original, calls = fixture(tmp_path)
    with desktop(original) as p:
        new_chat(p, "Recover execution")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        rid, _ = run_store.admit(
            original.state.history,
            cid,
            str(uuid4()),
            {"prompt": "Queued fixture"},
            2,
            time.time() + 120,
            "fixture",
            "fixture",
        )
        view = open_tasks(p)
        expect(view.locator(".run-state")).to_contain_text("queued")
    reopened = create_app(workspace=docs, history_directory=tmp_path / "history")
    with desktop(reopened) as p:
        view = open_tasks(p)
        view.get_by_label("Task conversation").select_option(cid)
        expect(view.locator(".run-state")).to_contain_text("interrupted")
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(rid)
        assert [r["id"] for r in reopened.state.history.export(cid)["runs"]] == [rid]
        assert not calls


def test_lost_submission_recovers_original_receipt_after_newer_admission(tmp_path):
    _, app, calls = fixture(tmp_path)
    with desktop(app) as p:
        _, submissions = watch(p)
        new_chat(p, "Receipt race")
        cid = p.get_by_label("Conversation", exact=True).input_value()
        store = app.state.history
        receipt = {}

        def lose_submission(route):
            response = route.fetch()
            assert response.ok
            receipt.update(response.json())
            response.dispose()
            # A receipt acknowledges admission before the worker necessarily finishes.
            deadline = time.monotonic() + 10
            while store.export(cid)["runs"][0]["status"] != "completed":
                assert time.monotonic() < deadline, "Original fixture run did not complete"
                time.sleep(0.02)
            newer = store.begin(cid, "Later independent entry", str(uuid4()))
            store.finish(newer, "completed")
            route.abort()

        p.route("**/conversations/" + cid + "/runs", lose_submission)
        entry = p.get_by_label("Message", exact=True)
        entry.fill("Request with a lost acknowledgement")
        entry.press("Enter")
        expect(p.locator(".composer-notice")).to_contain_text("Recovered the accepted run.")
        p.get_by_text("Execution details", exact=True).click()
        button(p, "Monitor this run").click()
        view = p.get_by_role("main", name="Tasks")
        view.get_by_text("Execution details", exact=True).click()
        expect(view.locator(".execution")).to_contain_text(receipt["id"])
        assert len(store.export(cid)["runs"]) == 2
        assert len(calls) == len(submissions) == 1
