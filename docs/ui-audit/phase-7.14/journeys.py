"""Cross-feature verification against the built desktop or its real Vite proxy."""

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FRONT = ROOT / "os_frontend"
sys.path.insert(0, str(ROOT / "llm-os"))
sys.path.insert(0, str(ROOT / "llm-os/tests/smoke"))
from phase2 import StaticFiles, create_app, local_browser, new_chat, serve
from phase705 import button, fixture
from phase706 import actions, files, index
from phase709 import preview
from phase710 import configured
from phase712 import center, refresh, repair
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright
from verify_phase3 import isolate


@contextmanager
def frontend(mode):
    if mode == "production":
        yield
        return
    from dev_desktop import development_desktop

    with development_desktop() as fixture:
        yield fixture


class Host:
    def __init__(self, fixture):
        self.fixture = fixture
        self.port = 0
        self.active = None

    def start(self, app):
        if self.fixture is None:
            app.mount("/", StaticFiles(directory=FRONT / "dist", html=True))
        server = self.fixture.serve(app) if self.fixture else serve(app, self.port)
        origin = server.__enter__()
        self.active = server
        self.port = urlsplit(origin).port
        return origin

    def stop(self):
        if self.active:
            server, self.active = self.active, None
            server.__exit__(None, None, None)


def visit(host, p, app):
    url = host.start(app)
    p.goto(url)
    repair(p, app)


def message(p, text, state="completed"):
    entry = p.get_by_label("Message", exact=True)
    entry.fill(text)
    entry.press("Enter")
    expect(p.locator(".term-msg--user").last).to_have_text(text)
    expect(p.locator(".run-state")).to_contain_text(state)


def choose(p, cid):
    button(p, "Assistant").click()
    p.get_by_label("Conversation", exact=True).select_option(cid)


def current(p):
    return p.get_by_label("Conversation", exact=True).input_value()


def same_workspace(docs, folder, provider):
    return create_app(workspace=docs, history_directory=folder / "history", local_provider=provider)


def journey_a(folder, host, p):
    # Settings and durable turns are different supported runtime profiles.
    from phase2 import load_config

    fixture_dir = folder / "provider"
    fixture_dir.mkdir()
    _, fixture_app, calls = fixture(fixture_dir)
    provider = fixture_app.state.local_provider
    app, path, _ = configured(folder)
    app.state.provider_factory = lambda cfg: provider
    visit(host, p, app)
    button(p, "Getting started").click()
    dlg = p.get_by_role("dialog", name="Getting started")
    button(dlg, "Next step").click()
    button(dlg, "Next step").click()
    button(dlg, "Finish guide").click()
    files(p)
    button(p, "Settings").click()
    button(p, "Check local connection").click()
    button(p, "Refresh installed models").click()
    p.get_by_label("Installed model", exact=True).select_option("qwen2.5:3b")
    button(p, "Use selected local model").click()
    button(p, "Save").click()
    expect(p.get_by_text("Saved settings awaiting runtime reload.")).to_be_visible()
    button(p, "Hot Reload").click()
    expect(p.get_by_text("Active runtime model", exact=False)).to_contain_text("qwen2.5:3b")
    docs = load_config(path).workspace_path
    host.stop()
    restart = create_app(
        configured=True,
        config_reader=lambda: load_config(path),
        provider_factory=lambda cfg: provider,
        history_directory=folder / "history",
    )
    visit(host, p, restart)
    button(p, "Settings").click()
    expect(p.get_by_text("Active runtime model", exact=False)).to_contain_text("qwen2.5:3b")
    host.stop()
    app = same_workspace(docs, folder, provider)
    visit(host, p, app)
    new_chat(p, "First visit")
    cid = current(p)
    message(p, "First fixture message")
    host.stop()
    app = same_workspace(docs, folder, provider)
    visit(host, p, app)
    expect(p.get_by_label("Conversation", exact=True)).to_have_value(cid)
    expect(p.locator(".term-msg--assistant").last).to_contain_text("Notebook response")
    assert len(app.state.history.export(cid)["runs"]) == len(calls) == 1
    return "Guide, Files, saved/reloaded synthetic model selection, explicit local profile restart, saved response and restored receipt"


def journey_b(folder, host, p):
    docs, app, _ = fixture(folder)
    target = docs / "plan.md"
    target.write_text("Site inspection\nThe Atlas audit deadline is Friday.", encoding="utf8")
    visit(host, p, app)
    new_chat(p, "Evidence")
    view = files(p)
    index(view, target.name)
    button(actions(view, target.name), "Ask AI").click()
    message(p, "What is the Atlas audit deadline?")
    cite = p.locator(".run-details .citation-link").first
    cite.click()
    expect(p.locator(".source-excerpt")).to_contain_text("Friday")
    button(p, "Open document").click()
    expect(view.locator("[data-cited=true]").last).to_contain_text("Friday")
    button(view, "Return to conversation").click()
    cite.click()
    expect(p.locator(".source-excerpt")).to_contain_text("Friday")
    target.write_text("The audit date changed in the synthetic workspace.", encoding="utf8")
    button(p, "Open document").click()
    expect(view.get_by_role("alert")).to_contain_text("stale")
    assert not view.locator("[data-cited=true]").count()
    return "Indexed file, grounded reply, cited lines, original preview and stale-version refusal after a real byte change"


def journey_c(folder, host, p):
    docs, app, _ = fixture(folder)
    provider = app.state.local_provider
    original = provider.chat
    contexts = []

    async def record(messages, **options):
        contexts.append(
            [
                m["content"]
                for m in messages
                if isinstance(m.get("content"), str)
                and m["content"].startswith("Saved context data (historical)")
            ]
        )
        return await original(messages, **options)

    provider.chat = record
    visit(host, p, app)
    new_chat(p, "Memory owner")
    owner = current(p)
    button(p, "Memory").click()
    button(p, "Add memory").click()
    p.get_by_label("Memory content").fill("Atlas preference amber")
    button(p, "Save memory").click()
    expect(p.get_by_role("region", name="Memory details")).to_contain_text("amber")
    new_chat(p, "Linked chat")
    linked = current(p)
    message(p, "Describe Atlas preference")
    assert contexts[-1] == []
    button(p, "Memory").click()
    p.get_by_label("Memory conversation").select_option(owner)
    p.locator(".memory-list button").first.click()
    p.get_by_label("Use in another conversation").select_option(linked)
    button(p, "Link memory").click()
    expect(p.get_by_text("Linked to the selected conversation.", exact=False)).to_be_visible()
    choose(p, linked)
    message(p, "Check Atlas preference")
    assert "amber" in str(contexts[-1])
    button(p, "Memory").click()
    p.get_by_label("Memory conversation").select_option(owner)
    p.locator(".memory-list button").first.click()
    button(p, "Edit memory").click()
    p.get_by_label("Memory content").fill("Atlas preference indigo")
    button(p, "Save memory").click()
    expect(p.get_by_role("region", name="Memory details")).to_contain_text("Revision 2")
    choose(p, linked)
    message(p, "Check corrected Atlas preference")
    assert "indigo" in str(contexts[-1]) and "amber" not in str(contexts[-1])
    button(p, "Memory").click()
    p.get_by_label("Memory conversation").select_option(owner)
    p.locator(".memory-list button").first.click()
    button(p, "Forget memory").click()
    button(p, "Confirm forget memory").click()
    expect(p.get_by_text("No saved memories in this conversation.")).to_be_visible()
    host.stop()
    app = same_workspace(docs, folder, provider)
    visit(host, p, app)
    choose(p, linked)
    message(p, "Inspect retained Atlas preference")
    assert contexts[-1] == []
    return "Unlinked, linked, corrected and forgotten context captured at the provider; restarted database excluded the forgotten value"


def journey_d(folder, host, p):
    app = create_app(rehearsal=True)
    visit(host, p, app)
    target = app.state.workspace / "draft.txt"
    target.write_bytes(b"old")
    button(p, "Approvals").click()
    for decision, text in [("Reject", "rejected"), ("Approve", "accepted")]:
        button(p, "Actions").click()
        preview(p, "edit", "draft.txt", text)
        expect(p.get_by_role("dialog")).to_contain_text(text)
        assert target.read_bytes() == b"old"
        button(p, decision).click()
        expect(p.get_by_role("dialog").get_by_role("status")).to_contain_text(
            "reject" if decision == "Reject" else "processed"
        )
        button(p, "Close").click()
        assert target.read_bytes() == (b"old" if decision == "Reject" else b"accepted")
    refresh(p)
    dlg = center(p)
    expect(dlg).to_contain_text("Approval rejected")
    p.keyboard.press("Escape")
    history = p.get_by_role("region", name="Approval history")
    expect(history.locator(".task-list button")).to_have_count(2)
    history.locator(".task-list button").first.click()
    expect(p.get_by_role("region", name="Approval details")).to_contain_text("approved")
    with app.state.history.tx() as db:
        assert (
            db.execute(
                "select count(*) from run where conversation='@rehearsal' and status='completed'"
            ).fetchone()[0]
            == 1
        )
    return "Two distinct edit previews, rejected bytes unchanged, approved bytes exact, one completed receipt, history and notification"


def journey_e(folder, host, p):
    docs, app, calls = fixture(folder)
    provider = app.state.local_provider
    visit(host, p, app)
    new_chat(p, "Long run")
    cid = current(p)
    message(p, "Hold for review", "running")
    button(p, "Minimize Assistant").click()
    files(p)
    button(p, "Tasks").click()
    p.get_by_role("button", name="Browse workspace history").click()
    p.locator(".task-list button").first.click()
    expect(p.locator(".run-state")).to_contain_text("running")
    p.reload()
    repair(p, app)
    choose(p, cid)
    button(p, "Cancel run").click()
    expect(p.locator(".run-state")).to_contain_text("cancelled")
    refresh(p)
    expect(center(p)).to_contain_text("Task cancelled")
    host.stop()
    app = same_workspace(docs, folder, provider)
    visit(host, p, app)
    choose(p, cid)
    expect(p.locator(".run-state")).to_contain_text("cancelled")
    assert len(calls) == len(app.state.history.export(cid)["runs"]) == 1
    return "Minimized running Assistant, Files, Tasks, refresh, re-pair, cancellation notice and one unreplayed durable run after restart"


def journey_f(folder, host, p):
    docs, app, calls = fixture(folder)
    provider = app.state.local_provider
    visit(host, p, app)
    new_chat(p, "Recovery")
    cid = current(p)
    message(p, "Hold for review", "running")
    host.stop()
    p.evaluate("window.dispatchEvent(new Event('online'))")
    expect(p.get_by_text("Connection interrupted", exact=True)).to_be_visible()
    app = same_workspace(docs, folder, provider)
    host.start(app)
    p.evaluate("window.dispatchEvent(new Event('online'))")
    expect(p.get_by_label("Pairing code")).to_be_visible()
    repair(p, app)
    choose(p, cid)
    rows = app.state.history.export(cid)["runs"]
    assert len(rows) == 1 and rows[0]["status"] in {"interrupted", "cancelled"} and len(calls) == 1
    with app.state.history.tx() as db:
        assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
        assert not db.execute("pragma foreign_key_check").fetchall()
    return (
        "Live backend stopped during a run, disconnection shown, re-paired same origin, SQLite checks clean, one "
        + rows[0]["status"]
        + " receipt"
    )


def journey_g(folder, host, p):
    _, app, calls = fixture(folder)
    visit(host, p, app)
    new_chat(p, "Tab handoff")
    cid = current(p)
    message(p, "First owner's operation")
    other = p.context.new_page()
    try:
        other.goto(p.url)
        repair(other, app)
        choose(other, cid)
        expect(other.locator(".run-state")).to_contain_text("completed")
        p.evaluate("window.dispatchEvent(new Event('online'))")
        expect(p.get_by_label("Pairing code")).to_be_visible()
        # Concurrent legitimate requests by the current owner to replay one key.
        from uuid import uuid4

        import httpx

        origin = other.url.rstrip("/")
        data = {"client_id": str(uuid4()), "prompt": "Current owner duplicate delivery"}
        with (
            httpx.Client(
                base_url=origin,
                trust_env=False,
                headers={"Origin": origin, "Authorization": "Bearer " + app.state.sessions.token},
            ) as client,
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            pending = [
                pool.submit(client.post, "/conversations/" + cid + "/runs", json=data)
                for _ in range(2)
            ]
            replies = [future.result() for future in pending]
            assert (
                all(r.is_success for r in replies) and len({r.json()["id"] for r in replies}) == 1
            )
        refresh(other)
        expect(other.locator(".term-msg--user").last).to_contain_text(
            "Current owner duplicate delivery", timeout=10000
        )
        app.state.sessions.until = 0
        other.evaluate("window.dispatchEvent(new Event('online'))")
        expect(other.get_by_label("Pairing code")).to_be_visible()
        assert len(app.state.history.export(cid)["runs"]) == len(calls) == 2
        assert not other.get_by_role("main", name="Assistant").count()
    finally:
        other.close()
    return "Second pairing revoked first tab; current owner sent concurrent matching requests, one receipt; expiry removed protected views"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["production", "development"])
    parser.add_argument("--only", default="ABCDEFG")
    args = parser.parse_args()
    functions = [journey_a, journey_b, journey_c, journey_d, journey_e, journey_f, journey_g]
    results = {}
    with tempfile.TemporaryDirectory(prefix="p714-") as directory:
        root = Path(directory)
        isolate(root / "profile", True)
        with frontend(args.mode) as fixture_server, sync_playwright() as pw, local_browser(pw) as browser:
            for key, fn in zip("ABCDEFG", functions):
                if key not in args.only:
                    continue
                folder = root / key
                folder.mkdir()
                host = Host(fixture_server)
                with browser.new_context(service_workers="block") as context:
                    p = context.new_page()
                    p.set_default_timeout(6000)
                    errors = []
                    external = []

                    def local(route, external=external):
                        if urlsplit(route.request.url).hostname == "127.0.0.1":
                            route.continue_()
                        else:
                            external.append(route.request.resource_type)
                            route.abort()

                    context.route("**/*", local)
                    p.on("pageerror", lambda err, errors=errors: errors.append(str(err)))
                    try:
                        detail = fn(folder, host, p)
                        assert not errors and not external, (errors, external)
                        results[key] = {"assertions_passed": True, "observation": detail}
                        if key == "G":
                            results[key]["simultaneously_authorized_tabs"] = False
                    except (AssertionError, BrowserError, RuntimeError) as err:
                        import traceback

                        traceback.print_exc(limit=4)
                        results[key] = {"assertions_passed": False, "error": str(err)[:600]}
                    finally:
                        p.close()
                        host.stop()
                print(args.mode, key, results[key], flush=True)
    out = HERE / (args.mode + "-journeys.json")
    if args.only != "ABCDEFG" and out.exists():
        results = {**json.loads(out.read_text(encoding="utf8")), **results}
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    assert all(v["assertions_passed"] for v in results.values())


if __name__ == "__main__":
    main()
