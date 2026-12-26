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
def serve(app, port=0):
    with socket.socket() as listener:
        if os.name == "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", port))
        listener.listen()
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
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
            assert not worker.is_alive(), "Loopback fixture did not shut down"


@contextmanager
def desktop(app):
    from playwright.sync_api import sync_playwright

    assets = Path(__file__).resolve().parents[3] / "os_frontend" / "dist"
    assert (assets / "index.html").is_file(), "Run the frontend production build first"
    app.mount("/", StaticFiles(directory=assets, html=True))
    external, errors = [], []
    with serve(app) as origin, sync_playwright() as playwright:
        with playwright.chromium.launch(channel="chrome") as browser, browser.new_context(service_workers="block") as context:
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
            yield page
            assert not external and not errors, (external, errors)


def test_read_only_desktop(tmp_path):
    folder = tmp_path / "ReviewFolder"
    folder.mkdir()
    note = folder / "note.txt"
    note.write_text("Phase two browser fixture.", encoding="utf-8")
    with desktop(create_app(workspace=tmp_path)) as page:
        page.get_by_role("button", name="workspace", exact=True).click()
        page.get_by_role("button", name="ReviewFolder").click()
        page.locator(".dir-name").filter(has_text="note.txt").click()
        preview = page.locator(".window").filter(has=page.locator(".win-title", has_text="note.txt"))
        preview.get_by_text(note.read_text(), exact=True).wait_for()
        preview.get_by_role("button", name="ReviewFolder").click()
        preview.locator(".dir-name").filter(has_text="note.txt").wait_for()
        assert page.request.post(page.url + "execute", data={"prompt": "fixture"}).status == 503
        assert page.request.get(page.url + "config").status == 404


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
        page.locator(".ww-settings-btn").click()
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
    with serve(model, port=11434), serve(create_app(workspace=tmp_path)) as origin:
        with httpx.Client(base_url=origin, trust_env=False, timeout=10) as client:
            response = client.post("/execute", json={"prompt": "Read note.txt"})
            response.raise_for_status()
            assert response.json()["response"] == note.read_text()
    assert len(requests) == 2
    assert all({tool["function"]["name"] for tool in call["tools"]} == {"read_file", "list_dir"}
               for call in requests)
    assert requests[1]["messages"][-1]["tool_call_id"] == "read1"
    assert list(tmp_path.iterdir()) == [note]
