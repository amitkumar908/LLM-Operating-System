"""Paired Settings workflows using the production bundle and synthetic Ollama metadata."""

import json

import httpx
import pytest
from phase2 import Config, create_app, desktop, load_config, save_config
from phase705 import button
from playwright.sync_api import expect


@pytest.fixture(autouse=True)
def reject_model_traffic(monkeypatch):
    attempts = []
    original = httpx.AsyncHTTPTransport.handle_async_request

    async def guarded(transport, request):
        if request.url.port == 11434 or request.url.host != "127.0.0.1":
            attempts.append((request.method, request.url.path))
            raise AssertionError("Unexpected model or external transport")
        return await original(transport, request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", guarded)
    yield
    assert not attempts


def configured(folder):
    doc = folder / "DocumentsFixture"
    doc.mkdir()
    path = folder / "settings.json"
    config = Config()
    config.agents.defaults.workspace = str(doc)
    config.agents.defaults.provider = "custom"
    config.agents.defaults.model = "previous:1b"
    config.agents.defaults.temperature = 0.5
    save_config(config, path)
    app = create_app(
        configured=True,
        config_reader=lambda: load_config(path, strict=True),
        config_writer=lambda cfg: save_config(cfg, path),
        history_directory=folder / "history",
    )
    calls = []

    def metadata(req):
        assert req.url.host == "127.0.0.1" and req.url.port == 11434
        calls.append((req.method, req.url.path))
        if req.url.path == "/api/tags":
            payload = {
                "models": [
                    {
                        "name": "qwen2.5:3b",
                        "size": 2 * 1024**3,
                        "details": {"parameter_size": "3B", "quantization_level": "Q4_K_M"},
                    }
                ]
            }
        elif req.url.path == "/api/ps":
            payload = {"models": []}
        else:
            assert req.url.path == "/api/show" and json.loads(req.content)["model"] == "qwen2.5:3b"
            payload = {"capabilities": ["completion", "tools"]}
        return httpx.Response(200, json=payload)

    app.state.inventory_client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(metadata))
    return app, path, calls


def test_installed_selected_active_and_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr("nanobot.api.model_discovery.free_memory", lambda: 1024)
    app, path, calls = configured(tmp_path)
    with desktop(app) as p:
        button(p, "Settings").click()
        expect(p.get_by_label("Temperature", exact=True)).to_have_value("0.5")
        assert not calls
        button(p, "Check local connection").click()
        expect(
            p.get_by_text("Selected model missing from the installed inventory.")
        ).to_be_visible()
        button(p, "Refresh installed models").click()
        select = p.get_by_label("Installed model", exact=True)
        select.select_option("qwen2.5:3b")
        expect(p.get_by_text("Not loaded", exact=False)).to_contain_text("Q4_K_M")
        expect(p.get_by_text("Limited headroom.", exact=False)).to_be_visible()
        button(p, "Use selected local model").click()
        button(p, "Save").click()
        expect(p.get_by_text("Saved settings awaiting runtime reload.")).to_be_visible()
        expect(p.get_by_text("Active runtime model", exact=False)).to_contain_text("previous:1b")
        assert load_config(path).agents.defaults.model == "qwen2.5:3b"
        button(p, "Hot Reload").click()
        expect(p.get_by_text("Active runtime model", exact=False)).to_contain_text("qwen2.5:3b")
        assert calls.count(("GET", "/api/tags")) == 4
        p.reload()
        p.get_by_label("Pairing code").fill(app.state.sessions.code)
        button(p, "Open workspace").click()
        button(p, "Settings").click()
        expect(p.get_by_text("Saved selection", exact=False)).to_contain_text("qwen2.5:3b")
        assert calls.count(("GET", "/api/tags")) == 4


def test_validation_recovery_credentials_and_diagnostics(tmp_path):
    app, path, calls = configured(tmp_path)
    with desktop(app) as p:
        button(p, "Settings").click()
        field = p.get_by_label("Temperature", exact=True)
        field.fill("4")
        expect(button(p, "Save")).to_be_disabled()
        button(p, "Discard changes").click()
        expect(field).to_have_value("0.5")
        button(p, "Restore section defaults").click()
        expect(field).to_have_value("0.1")
        p.route(
            "**/config",
            lambda route: route.abort() if route.request.method == "PUT" else route.continue_(),
        )
        button(p, "Save").click()
        expect(p.get_by_text("Backend disconnected.", exact=False)).to_be_visible()
        expect(field).to_have_value("0.1")
        p.unroute("**/config")
        button(p, "Save").click()
        expect(p.get_by_text("Configuration saved.", exact=True)).to_be_visible()
        button(p, "Execution").click()
        p.get_by_label("Context token budget", exact=True).fill("64")
        expect(button(p, "Save")).to_be_disabled()
        button(p, "Discard changes").click()
        button(p, "Memory and privacy").click()
        expect(p.get_by_label("Conversation context messages", exact=True)).to_have_value("100")
        button(p, "Workspace").click()
        expect(p.get_by_text("Current workspace", exact=False)).to_contain_text("DocumentsFixture")
        button(p, "Credentials").click()
        for key in ("synthetic-first-secret", "synthetic-second-secret"):
            p.get_by_label("Replacement credential").fill(key)
            button(p, "Save credential").click()
            expect(p.get_by_text("OpenAI credential", exact=False)).to_contain_text(
                "Configured", ignore_case=False
            )
            expect(button(p, "Save credential")).to_be_enabled()
            assert load_config(path).providers.openai.api_key == key
            assert key not in p.content() and key not in p.evaluate(
                "JSON.stringify([localStorage,sessionStorage])"
            )
        p.once("dialog", lambda dialog: dialog.dismiss())
        button(p, "Remove credential").click()
        assert load_config(path).providers.openai.api_key == key
        p.once("dialog", lambda dialog: dialog.accept())
        button(p, "Remove credential").click()
        expect(p.get_by_text("OpenAI credential", exact=False)).to_contain_text("Unconfigured")
        button(p, "Diagnostics").click()
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=p.url.rstrip("/"))
        button(p, "Copy sanitized diagnostics").click()
        expect(p.get_by_text("Sanitized diagnostics copied.")).to_be_visible()
        copied = json.loads(p.evaluate("navigator.clipboard.readText()"))
        assert set(copied) == {
            "version",
            "profile",
            "workspaceAvailable",
            "databaseOpen",
            "routingReady",
            "restartRequired",
            "inventoryReachable",
        }
        assert copied["profile"] == "configured" and copied["inventoryReachable"] is None
        assert "DocumentsFixture" not in str(copied) and key not in str(copied)
        button(p, "Workspace").click()
        next_directory = tmp_path / "NextWorkspace"
        next_directory.mkdir()
        p.get_by_label("Workspace for next restart").fill(str(next_directory))
        p.once("dialog", lambda dialog: dialog.dismiss())
        button(p, "Save").click()
        assert load_config(path).workspace_path.name == "DocumentsFixture"
        p.once("dialog", lambda dialog: dialog.accept())
        button(p, "Save").click()
        expect(p.get_by_text("Restart required. Stop and restart", exact=False)).to_be_visible()
        expect(p.get_by_text("Saved directory", exact=False)).to_contain_text("NextWorkspace")
        expect(p.get_by_text("Current workspace", exact=False)).to_contain_text("DocumentsFixture")
        button(p, "Hot Reload").click()
        expect(p.get_by_text("Restart required for agents.defaults.workspace", exact=True)).to_be_visible()
        button(p, "Memory and privacy").click()
        button(p, "Review memories and expiry").click()
        expect(p.get_by_role("main", name="Memory")).to_be_visible()
        button(p, "Settings").click()
        button(p, "Integrations").click()
        expect(p.get_by_text("Execute shell commands", exact=True)).to_be_visible()
        button(p, "Open Approval Center").click()
        expect(p.get_by_role("main", name="Approvals")).to_be_visible()
        assert not app.state.enabled and not calls


def test_keyboard_narrow_theme_and_session_expiry(tmp_path):
    app = create_app(workspace=tmp_path)
    with desktop(app) as p:
        button(p, "Application launcher").focus()
        p.keyboard.press("Enter")
        p.get_by_label("Search apps and workspace files").fill("Settings")
        p.keyboard.press("Enter")
        appearance = p.get_by_role("combobox", name="Appearance")
        expect(appearance).to_be_visible()
        other = p.context.new_page()
        other.goto(p.url)
        for theme in ("light", "dark"):
            appearance.select_option(theme)
            other.wait_for_function("v=>document.documentElement.dataset.theme===v", arg=theme)
        appearance.select_option("system")
        colors = []
        for scheme in ("dark", "light"):
            p.emulate_media(color_scheme=scheme)
            colors.append(p.evaluate("getComputedStyle(document.body).backgroundColor"))
        assert colors[0] != colors[1] and not p.locator("html").get_attribute("data-theme")
        other.close()
        p.set_viewport_size({"width": 360, "height": 800})
        button(p, "Diagnostics").click()
        expect(p.get_by_text("Paired backend connected", exact=False)).to_be_visible()
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        button(p, "AI models").click()
        expect(button(p, "Check local connection")).to_be_enabled()
        assert not button(p, "Save").count()
        app.state.sessions.until = 0
        button(p, "Refresh").click()
        expect(p.get_by_label("Pairing code")).to_be_visible()


def test_conflict_refresh_and_endpoint_repair(tmp_path):
    app, path, calls = configured(tmp_path)
    with desktop(app) as p:
        button(p, "Settings").click()
        field = p.get_by_label("Temperature", exact=True)
        field.fill("0.4")
        # Another editor changes the synthetic file after the browser's read.
        other = load_config(path, strict=True)
        other.agents.defaults.temperature = 0.7
        other.providers.custom.api_base = "https://example.invalid/v1"
        save_config(other, path)
        button(p, "Save").click()
        expect(p.get_by_text("Settings changed.", exact=False)).to_be_visible()
        expect(field).to_have_value("0.4")
        assert load_config(path, strict=True).agents.defaults.temperature == 0.7
        p.once("dialog", lambda dialog: dialog.accept())
        button(p, "Refresh").click()
        expect(field).to_have_value("0.7")
        expect(
            p.get_by_text("The saved custom endpoint is unsupported.", exact=False)
        ).to_be_visible()
        button(p, "Check local connection").click()
        p.get_by_label("Installed model").select_option("qwen2.5:3b")
        expect(p.get_by_text("Advertises completion and tool calling.", exact=True)).to_be_visible()
        expect(button(p, "Use selected local model")).to_be_disabled()
        assert calls and all(route.startswith("/api/") for _, route in calls)
