"""Complete the additional search, successful-task, approval and receipt checks for 8.10."""

import asyncio
import threading
from unittest.mock import patch

import journeys
from phase705 import button, fixture
from phase712 import center, refresh
from playwright.sync_api import expect


def document(fn, folder, host, p):
    opened = journeys.files

    def search(page):
        view = opened(page)
        view.get_by_label("Search scope").select_option("workspace")
        view.get_by_label("Search filenames").fill("plan.md")
        expect(view.get_by_title("plan.md", exact=True)).to_be_visible()
        return view

    with patch.object(journeys, "files", search):
        return (
            fn(folder, host, p)
            + "; workspace filename search located the selected source"
        )


def approval(fn, folder, host, p):
    preview = journeys.preview

    def inspect(page, *args):
        preview(page, *args)
        button(page, "Close").click()
        refresh(page)
        dialog = center(page)
        row = dialog.locator("li").filter(has_text="Approval required").first
        button(row, "Open approval").click()
        expect(button(page, "Approve")).to_be_visible()

    with patch.object(journeys, "preview", inspect):
        return (
            fn(folder, host, p)
            + "; both pending changes were opened from their notification"
        )


def task(folder, host, p):
    _, app, _ = fixture(folder)
    finished = threading.Event()
    provider = app.state.local_provider
    chat = provider.chat

    async def gated(messages, **options):
        for _ in range(400):
            if finished.is_set():
                break
            await asyncio.sleep(0.05)
        return await chat(messages, **options)

    provider.chat = gated
    journeys.visit(host, p, app)
    journeys.new_chat(p, "Observed task")
    cid = journeys.current(p)
    journeys.message(p, "Complete the synthetic task", "running")
    store = app.state.history
    rid = store.export(cid)["runs"][0]["id"]
    button(p, "Minimize Assistant").click()
    button(p, "Tasks").click()
    button(p, "Browse workspace history").click()
    p.locator(".task-list button").first.click()
    expect(p.locator(".run-state")).to_contain_text("running")
    journeys.files(p)
    finished.set()
    expect(p.get_by_title("Notification Center", exact=True)).to_have_attribute(
        "aria-label", "Notification Center, 1 unread", timeout=21000
    )
    row = center(p).locator("li").filter(has_text="Task completed")
    button(row, "Open task").click()
    view = p.get_by_role("main", name="Tasks")
    if view.locator("details.execution").first.get_attribute("open") is None:
        view.get_by_text("Execution details", exact=True).click()
    expect(view.locator(".execution").first).to_contain_text(rid)
    assert len(store.export(cid)["runs"]) == 1
    return "Monitored a running task, switched to Files, received completion and opened its exact execution identity"


def recovery(fn, folder, host, p):
    apps = []
    posts = []
    start = host.start

    def watch(app):
        apps.append(app)
        return start(app)

    def submitted(req):
        if req.method == "POST" and req.url.endswith("/runs"):
            posts.append((req.url, req.post_data_json))

    p.on("request", submitted)
    try:
        with patch.object(host, "start", watch):
            result = fn(folder, host, p)
    finally:
        p.remove_listener("request", submitted)
    assert len(posts) == 1
    url, body = posts[0]
    app = apps[-1]
    cid = journeys.current(p)
    runs = app.state.history.export(cid)["runs"]
    assert len(runs) == 1
    response = p.request.post(
        url,
        data=body,
        headers={
            "Origin": p.url.rstrip("/"),
            "Authorization": "Bearer " + app.state.sessions.token,
        },
    )
    assert response.ok and response.json()["id"] == runs[0]["id"]
    assert len(app.state.history.export(cid)["runs"]) == 1
    return (
        result
        + "; retried retained request identity against restarted backend and recovered the same execution"
    )


def execute(fn, key, folder, host, p):
    if key == "b":
        return document(fn, folder, host, p)
    if key == "d":
        return approval(fn, folder, host, p)
    if key == "e":
        return task(folder, host, p)
    if key == "f":
        return recovery(fn, folder, host, p)
    return fn(folder, host, p)
