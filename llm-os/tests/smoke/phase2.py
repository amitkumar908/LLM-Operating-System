"""Opt-in browser and loopback protocol checks. Run explicitly as documented in README."""

import json
import os
import socket
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from nanobot.config.loader import load_config, save_config
from nanobot.config.schema import Config
from nanobot.server import create_app


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch):
    for name in os.environ.copy():
        if name.startswith(("NANOBOT_", "LLM_OS_")):
            monkeypatch.delenv(name)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")


@contextmanager
def serve(app, port=0, listener=None):
    prebound = listener is not None
    with listener or socket.socket() as listener:
        if not prebound:
            if os.name == "nt":
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(("127.0.0.1", port))
        listener.listen()
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        # Leave time inside the fixture's ten-second deadline for lifespan and lease cleanup.
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=5))
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not worker.is_alive() or time.monotonic() >= deadline:
                    pytest.fail("Loopback fixture did not start")
                time.sleep(0.01)
            yield address
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            if worker.is_alive():
                state = server.server_state
                pytest.fail(f"Loopback fixture did not shut down: {len(state.connections)} connections, "
                            f"{len(state.tasks)} requests, lifespan shutdown received="
                            f"{server.lifespan.shutdown_event.is_set()}")


@contextmanager
def desktop(app):
    from playwright.sync_api import sync_playwright

    assets = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"
    assert (assets / "index.html").is_file(), "Run the frontend production build first"
    app.mount("/", StaticFiles(directory=assets, html=True))
    external, errors = [], []
    with serve(app) as origin, sync_playwright() as playwright:
        with local_browser(playwright) as browser, browser.new_context(service_workers="block") as context:
            def allow_local(route):
                if urlsplit(route.request.url).netloc == urlsplit(origin).netloc:
                    route.continue_()
                else:
                    external.append(route.request.url)
                    route.abort()

            context.route("**/*", allow_local)
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(origin)
            page.get_by_label("Pairing code").fill(app.state.sessions.code)
            page.get_by_role("button", name="Open workspace").click()
            page.get_by_role("button", name="Assistant", exact=True).wait_for()
            yield page
            assert not external and not errors, (external, errors)


def local_browser(playwright):
    return playwright.chromium.launch(channel="chrome", args=[
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
        "--disable-background-networking",
    ])


def new_chat(page, title):
    page.get_by_role("button", name="New chat", exact=True).click()
    page.get_by_label("Conversation title").fill(title)
    page.get_by_role("button", name="Create chat", exact=True).click()
    page.get_by_role("option", name=title, exact=True).wait_for(state="attached")


def test_read_only_desktop(tmp_path):
    folder = tmp_path / "ReviewFolder"
    folder.mkdir()
    note = folder / "note.txt"
    note.write_text("Phase two browser fixture.", encoding="utf-8")
    app = create_app(workspace=tmp_path)
    with desktop(app) as page:
        page.get_by_role("button", name="Desktop", exact=True).click()
        page.get_by_role("button", name="workspace", exact=True).click()
        page.get_by_role("button", name="ReviewFolder").click()
        page.locator(".dir-name").filter(has_text="note.txt").click()
        preview = page.locator(".window").filter(has=page.locator(".win-title", has_text="note.txt"))
        preview.get_by_text(note.read_text(), exact=True).wait_for()
        preview.get_by_role("button", name="ReviewFolder").click()
        preview.locator(".dir-name").filter(has_text="note.txt").wait_for()
        assert page.request.post(page.url + "execute", headers={"Origin": page.url.rstrip("/"),
                                 "Authorization": "Bearer " + app.state.sessions.token}, data={"prompt": "fixture"}).status == 503
        assert page.request.get(page.url + "config", headers={"Authorization": "Bearer " + app.state.sessions.token}).status == 404


def test_saved_terminal_restores_selected_conversation_after_pairing(tmp_path):
    from nanobot.providers.base import LLMProvider, LLMResponse

    class Echo(LLMProvider):
        def get_default_model(self):
            return "offline"
        async def chat(self, messages, **kwargs):
            return LLMResponse("Recorded locally.")

    docs = tmp_path / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=tmp_path/"app", local_provider=Echo())
    with desktop(app) as page:
        def open_terminal():
            page.get_by_role("button", name="Assistant", exact=True).click()
        open_terminal()
        new_chat(page, "Notebook")
        prompt = page.get_by_label("Message",exact=True)
        page.get_by_role("option",name="Notebook").wait_for(state="attached")
        prompt.fill("Save this synthetic turn")
        prompt.press("Enter")
        page.get_by_text("Recorded locally.",exact=True).wait_for()
        selected = page.get_by_label("Conversation",exact=True).input_value()
        assert selected
        page.reload()
        app.state.sessions.issue_code()
        page.get_by_label("Pairing code").fill(app.state.sessions.code)
        page.get_by_role("button", name="Open workspace").click()
        open_terminal()
        page.get_by_text("Recorded locally.",exact=True).wait_for()
        assert page.get_by_label("Conversation",exact=True).input_value()==selected
        assert len(app.state.history.conversations())==1


def test_saved_tabs_and_server_restart_on_same_origin(tmp_path):
    from playwright.sync_api import sync_playwright

    from nanobot.providers.base import LLMProvider, LLMResponse

    class LocalEcho(LLMProvider):
        def get_default_model(self):
            return "offline"
        async def chat(self,messages,**kwargs):
            return LLMResponse("Fixture reply for "+messages[-1]["content"])

    def application(root):
        app=create_app(workspace=root,history_directory=tmp_path/"private",local_provider=LocalEcho())
        app.mount("/",StaticFiles(directory=Path(__file__).resolve().parents[3]/"os_frontend"/"dist",html=True))
        return app

    def open_paired(page,url,app):
        page.goto(url)
        app.state.sessions.issue_code()
        page.get_by_label("Pairing code").fill(app.state.sessions.code)
        page.get_by_role("button",name="Open workspace").click()
        page.get_by_role("button", name="Assistant", exact=True).click()

    def create(page,title):
        new_chat(page, title)
        page.get_by_role("option",name=title).wait_for(state="attached")
        return page.get_by_label("Conversation",exact=True).input_value()

    def submit(page,prompt):
        entry=page.get_by_label("Message",exact=True)
        entry.fill(prompt)
        entry.press("Enter")
        page.get_by_text("Fixture reply for "+prompt,exact=True).wait_for()

    docs=tmp_path/"first"
    other=tmp_path/"second"
    docs.mkdir()
    other.mkdir()
    with sync_playwright() as pw, local_browser(pw) as browser, browser.new_context(service_workers="block") as ctx:
        first,second=ctx.new_page(),ctx.new_page()
        app=application(docs)
        with serve(app) as origin:
            port=urlsplit(origin).port
            ctx.route("**/*",lambda route:route.continue_() if urlsplit(route.request.url).netloc==urlsplit(origin).netloc else route.abort())
            open_paired(first,origin,app)
            one=create(first,"One")
            submit(first,"first message")
            submit(first,"second message")
            open_paired(second,origin,app)
            assert second.get_by_label("Conversation",exact=True).input_value()==""
            two=create(second,"Two")
            submit(second,"other message")
            selector=second.get_by_label("Conversation",exact=True)
            selector.select_option(one)
            second.get_by_text("first message",exact=True).wait_for()
            selector.select_option(two)
            second.get_by_text("other message",exact=True).wait_for()
            assert not second.get_by_text("first message",exact=True).count()
        restarted=application(docs)
        with serve(restarted,port) as origin:
            open_paired(first,origin,restarted)
            first.get_by_text("second message",exact=True).wait_for()
            assert first.get_by_label("Conversation",exact=True).input_value()==one
            submit(first,"continued after restart")
            assert len(restarted.state.history.export(one)["runs"])==3
        first.evaluate("id=>sessionStorage.setItem('llmos.selected-task.'+id, 'old-fixture-task')", one)
        switched=application(other)
        with serve(switched,port) as origin:
            open_paired(first,origin,switched)
            first.get_by_text("The selected conversation is unavailable in this workspace.").wait_for()
            assert first.get_by_label("Conversation",exact=True).input_value()==""
            assert switched.state.history.conversations()==[]
            assert first.evaluate("id=>sessionStorage.getItem('llmos.selected-task.'+id)", one) is None


def test_terminal_displays_model_failure_as_error(tmp_path):
    with desktop(create_app(workspace=tmp_path)) as page:
        page.get_by_role("button", name="Assistant", exact=True).click()
        page.get_by_label("Conversation",exact=True).select_option("temporary")
        prompt = page.get_by_placeholder("Enter prompt (Shift+Enter for newline)")
        prompt.fill("Say hello")
        prompt.press("Enter")
        page.locator(".term-msg--error").get_by_text("No model configured for this profile").wait_for()


def test_terminal_preserves_provider_error_codes(tmp_path):
    from nanobot.providers.base import LLMProvider
    from nanobot.providers.errors import Failure, InferenceError

    failures = list(Failure)
    pending = iter(failures)

    class Faults(LLMProvider):
        def get_default_model(self):
            return "fixture"

        async def chat(self, **kwargs):
            raise InferenceError(next(pending))

    with desktop(create_app(workspace=tmp_path, local_provider=Faults())) as page:
        page.get_by_role("button", name="Assistant", exact=True).click()
        page.get_by_label("Conversation",exact=True).select_option("temporary")
        prompt = page.get_by_label("Message",exact=True)
        for code in failures:
            prompt.fill("A short synthetic question")
            prompt.press("Enter")
            page.locator(".term-msg--error").get_by_text(f"({code.value})").wait_for()


def test_configured_settings(tmp_path):
    config = Config()
    config.agents.defaults.workspace = str(tmp_path / "workspace")
    config.agents.defaults.provider = "custom"
    config.providers.custom.api_key = "synthetic-browser-key"
    path = tmp_path / "settings.json"
    save_config(config, path)
    app = create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                     config_writer=lambda value: save_config(value, path))
    with desktop(app) as page:
        page.get_by_role("button", name="Settings", exact=True).click()
        page.get_by_label("Max Tokens").fill("2048")
        with page.expect_request(lambda req: req.method == "PUT" and urlsplit(req.url).path == "/config") as sent:
            page.get_by_role("button", name="Save").click()
        assert sent.value.post_data_json == {"patch": {"agents": {"defaults": {"maxTokens": 2048}}}}
        page.get_by_text("Configuration saved.", exact=False).wait_for()
        page.get_by_role("button", name="Hot Reload").click()
        page.get_by_text("max_tokens", exact=True).wait_for()
    saved = load_config(path, strict=True)
    assert saved.agents.defaults.max_tokens == 2048
    assert saved.providers.custom.api_key == config.providers.custom.api_key


def test_local_model_file_tool_over_tcp(tmp_path, monkeypatch):
    note = tmp_path / "note.txt"
    note.write_text("Synthetic loopback observation", encoding="utf-8")
    requests = []
    model = FastAPI()

    @model.post("/v1/chat/completions")
    async def complete(body: dict):
        requests.append(body)
        if len(requests) == 1:
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "read1", "type": "function",
                "function": {"name": "read_file", "arguments": json.dumps({"path": note.name})},
            }]}
            reason = "tool_calls"
        else:
            message = {"role": "assistant", "content": body["messages"][-1]["content"]}
            reason = "stop"
        return {"id": "fixture", "created": 1, "object": "chat.completion", "model": "fixture",
                "choices": [{"index": 0, "finish_reason": reason, "message": message}]}

    monkeypatch.setenv("LLM_OS_LOCAL_MODEL", "fixture")
    app = create_app(workspace=tmp_path)
    with serve(model, port=11434), serve(app) as origin:
        with httpx.Client(base_url=origin, trust_env=False, timeout=10) as client:
            client.headers["Origin"] = origin
            session = client.post("/session", json={"code": app.state.sessions.code})
            client.headers["Authorization"] = "Bearer " + session.json()["token"]
            response = client.post("/execute", json={"prompt": "Read note.txt"})
            response.raise_for_status()
            assert response.json()["response"] == note.read_text()
    assert len(requests) == 2
    assert {tool["function"]["name"] for tool in requests[0]["tools"]} == {"read_file"}
    assert not requests[1].get("tools")
    assert requests[1]["messages"][-1]["tool_call_id"] == "read1"
    assert list(tmp_path.iterdir()) == [note]


def test_approval_dialog_verifies_disk_effect_and_rejection():
    app = create_app(rehearsal=True)
    with desktop(app) as page:
        root = app.state.workspace
        page.get_by_role("button", name="Approvals", exact=True).click()
        page.get_by_role("button", name="Actions", exact=True).click()
        page.get_by_label("Workspace file").fill("browser.txt")
        page.get_by_label("Proposed text").fill("synthetic browser approval")
        page.get_by_role("button", name="Preview", exact=True).click()
        page.get_by_text("synthetic browser approval", exact=True).wait_for()
        assert not list(root.iterdir())
        page.get_by_role("button", name="Approve", exact=True).click()
        page.get_by_role("status").filter(has_text="applied").wait_for()
        assert (root / "browser.txt").read_text() == "synthetic browser approval"
        page.get_by_label("Operation").select_option("edit")
        page.get_by_label("Workspace file").fill("browser.txt")
        page.get_by_label("Proposed text").fill("rejected revision")
        page.get_by_role("button", name="Preview", exact=True).click()
        page.get_by_role("button", name="Reject", exact=True).click()
        page.get_by_role("status").filter(has_text="reject").wait_for()
        assert (root / "browser.txt").read_text() == "synthetic browser approval"
    assert not root.exists()


def test_vite_development_proxy(tmp_path):
    from dev_desktop import development_desktop
    from playwright.sync_api import sync_playwright

    app = create_app(workspace=tmp_path)
    (tmp_path / "development-note.txt").write_text("offline dev fixture")
    with development_desktop() as fixture, fixture.serve(app) as dev, sync_playwright() as playwright:
        with local_browser(playwright) as browser:
            page = browser.new_page()
            page.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc ==
                       urlsplit(dev).netloc else route.abort())
            page.goto(dev)
            page.get_by_label("Pairing code").fill(app.state.sessions.code)
            page.get_by_role("button", name="Open workspace").click()
            page.get_by_role("button", name="Files", exact=True).click()
            page.get_by_text("development-note.txt", exact=True).click()
            page.get_by_text("offline dev fixture", exact=True).wait_for()
            page.get_by_role("button", name="Settings", exact=True).click()
            page.get_by_role("button", name="Diagnostics", exact=True).click()
            page.get_by_text("Paired backend connected", exact=False).wait_for()
            page.get_by_role("button", name="Integrations", exact=True).click()
            page.get_by_text("Execute shell commands", exact=True).wait_for()
            page.get_by_role("button", name="Open Approval Center").click()
            page.get_by_text("No matching records.", exact=True).wait_for()


def test_second_tab_replaces_session_and_refresh_requires_pairing():
    app = create_app(rehearsal=True)
    with desktop(app) as first:
        first.get_by_role("button", name="Approvals", exact=True).click()
        first.get_by_role("button", name="Actions", exact=True).click()
        first.get_by_label("Workspace file").fill("tab.txt")
        first.get_by_label("Proposed text").fill("temporary")
        first.get_by_role("button", name="Preview", exact=True).click()
        first.get_by_role("button", name="Approve", exact=True).wait_for()
        second = first.context.new_page()
        second.goto(first.url)
        second.get_by_label("Pairing code").fill(app.state.sessions.code)
        second.get_by_role("button", name="Open workspace").click()
        second.get_by_role("button", name="Approvals", exact=True).wait_for()
        first.get_by_role("button", name="Approve", exact=True).click()
        first.get_by_label("Pairing code").wait_for()
        assert list(app.state.workspace.iterdir()) == [] and not app.state.approvals
        second.reload()
        second.get_by_label("Pairing code").wait_for()


def test_owner_migrates_legacy_settings_in_browser(tmp_path):
    config = Config()
    config.agents.defaults.workspace = str(tmp_path / "documents")
    config.providers.openai.api_key = "synthetic-migration-key"
    path = tmp_path / "settings.json"
    path.write_text(config.model_dump_json(by_alias=True), encoding="utf-8")
    app = create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                     config_writer=lambda value: save_config(value, path))
    with desktop(app) as page:
        page.get_by_role("button", name="Settings", exact=True).click()
        migrate = page.get_by_role("button", name="Protect saved settings")
        with page.expect_request(lambda req: req.method == "PUT" and urlsplit(req.url).path == "/config") as sent:
            migrate.click()
        assert sent.value.post_data_json == {"patch": {}}
        migrate.wait_for(state="detached")
        assert config.providers.openai.api_key not in page.content()
    assert config.providers.openai.api_key.encode() not in path.read_bytes()
    assert load_config(path, strict=True).providers.openai.api_key == config.providers.openai.api_key


def test_durable_terminal_refresh_cancel_and_source_inspection(tmp_path):
    import asyncio

    from nanobot.providers.base import LLMProvider, LLMResponse

    class Controlled(LLMProvider):
        calls = 0

        def get_default_model(self):
            return "synthetic"

        async def chat(self, messages, **kwargs):
            self.calls += 1
            if self.calls == 1:
                await asyncio.Event().wait()
            data = json.loads(messages[-1]["content"])
            return LLMResponse(json.dumps({"quotes":[{"source":0,"quote":data["documents"][0]["text"]}]}))

    provider = Controlled()
    docs = tmp_path / "documents"
    docs.mkdir()
    (docs / "flight.txt").write_text("The survey flight leaves on Friday.")
    app = create_app(workspace=docs, history_directory=tmp_path/"history", local_provider=provider)
    with desktop(app) as page:
        def terminal():
            page.get_by_role("button", name="Assistant", exact=True).click()

        terminal()
        new_chat(page, "Flight")
        page.get_by_role("option",name="Flight").wait_for(state="attached")
        entry = page.get_by_label("Message",exact=True)
        entry.fill("Slow request")
        entry.press("Enter")
        page.get_by_text("· running",exact=False).wait_for()
        page.reload()
        app.state.sessions.issue_code()
        page.get_by_label("Pairing code").fill(app.state.sessions.code)
        page.get_by_role("button",name="Open workspace").click()
        terminal()
        page.get_by_role("button",name="Cancel run").click()
        page.get_by_text("· cancelled",exact=False).wait_for()
        assert provider.calls == 1
        page.get_by_text("Execution details",exact=True).click()
        page.get_by_text("cancelling",exact=True).wait_for()
        page.get_by_role("button",name="Documents",exact=True).click()
        page.get_by_role("button",name="Index a document").click()
        page.get_by_label("Document relative path").fill("flight.txt")
        page.get_by_role("button",name="Index document").click()
        page.get_by_text("Document indexed",exact=False).wait_for()
        entry.fill("When does the survey flight leave?")
        entry.press("Enter")
        assert page.get_by_label("Answer assessment").inner_text() == "Supported by cited evidence"
        page.get_by_role("button",name="flight.txt · Line 1").click()
        panel = page.get_by_role("complementary", name="Source evidence")
        panel.get_by_role("heading", name="flight.txt").wait_for()
        assert panel.locator("blockquote").inner_text() == "The survey flight leaves on Friday."
        assert provider.calls == 2


def test_lost_saved_submission_then_intentional_identical_prompt(tmp_path):
    from nanobot.providers.base import LLMProvider, LLMResponse

    calls = []

    class ReceiptProvider(LLMProvider):
        def get_default_model(self):
            return "offline"

        async def chat(self, **kwargs):
            calls.append(1)
            return LLMResponse(f"Receipt number {len(calls)}")

    provider = ReceiptProvider()
    docs = tmp_path / "docs"
    docs.mkdir()
    app = create_app(workspace=docs, history_directory=tmp_path/"history", local_provider=provider)
    with desktop(app) as page:
        page.get_by_role("button", name="Assistant", exact=True).click()
        new_chat(page, "Receipts")
        page.get_by_role("option", name="Receipts").wait_for(state="attached")
        keys = []
        run_ids = []
        def intercept(route):
            if route.request.method != "POST":
                route.fallback()
                return
            keys.append(route.request.post_data_json["client_id"])
            response = route.fetch()
            assert response.ok
            run_ids.append(response.json()["id"])
            if len(keys) == 1:
                route.abort()
            else:
                route.fulfill(response=response)
        page.route("**/conversations/*/runs", intercept)
        # Lose the first status poll as well. Refresh should only reconnect the reader.
        def unavailable(route):
            route.fulfill(status=503, json={"detail": "Temporary fixture outage"})
        page.route("**/runs/*", unavailable, times=1)
        entry = page.get_by_label("Message",exact=True)
        for i in (1, 2):
            entry.fill("Repeat deliberate synthetic request")
            entry.press("Enter")
            if i == 1:
                page.get_by_text("Service unavailable. Check the connection and refresh status.", exact=False).wait_for()
                assert not page.get_by_text("Temporary fixture outage").count()
                page.get_by_role("button", name="Refresh status").click()
            page.get_by_text(f"Receipt number {i}", exact=True).wait_for()
            assert entry.input_value() == ""
        assert len(set(keys)) == len(set(run_ids)) == len(calls) == 2
