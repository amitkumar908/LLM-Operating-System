"""Settings metadata, optimistic writes and workspace handover with disposable fixtures."""

import json

import httpx
import pytest
from phase2_support import FixtureProvider, client_for, configuration

from nanobot.config.loader import load_config, save_config
from nanobot.server import create_app


def app_for(folder):
    directory = folder / "first"
    directory.mkdir(exist_ok=True)
    path = folder / "settings.json"
    if not path.exists():
        cfg = configuration(directory)
        cfg.agents.defaults.provider = "custom"
        save_config(cfg, path)
    return create_app(
        configured=True,
        config_reader=lambda: load_config(path, strict=True),
        config_writer=lambda cfg: save_config(cfg, path),
        history_directory=folder / "history",
        provider_factory=lambda cfg: FixtureProvider(cfg.agents.defaults.model),
    )


async def test_read_only_status_uses_actual_agent_without_reading_config(tmp_path):
    def unexpected_config():
        raise AssertionError("Local status must use the active agent")

    app = create_app(
        workspace=tmp_path,
        local_provider=FixtureProvider("local-fixture"),
        config_reader=unexpected_config,
    )
    async with client_for(app) as c:
        status = (await c.get("/settings/status")).json()
        assert status["effective"]["maxTokens"] == app.state.agent.max_tokens
        assert status["effective"]["model"] == "local-fixture"
        assert (await c.get("/config")).status_code == 404


def transport(app, respond):
    app.state.inventory_client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(respond))


async def patch(client, revision, **fields):
    return await client.put(
        "/config", headers={"If-Match": revision}, json={"patch": {"agents": {"defaults": fields}}}
    )


async def test_explicit_inventory_and_selection(tmp_path, monkeypatch):
    calls = []

    def respond(req):
        assert req.url.host == "127.0.0.1" and req.url.port == 11434
        calls.append((req.method, req.url.path))
        if req.url.path == "/api/tags":
            data = {
                "models": [
                    {
                        "name": "qwen2.5:3b",
                        "size": 300,
                        "details": {"parameter_size": "3B", "quantization_level": "Q4_K_M"},
                    },
                    {"name": "idle:7b"},
                ]
            }
        elif req.url.path == "/api/ps":
            data = {"models": [{"name": "idle:7b"}]}
        else:
            assert req.url.path == "/api/show" and json.loads(req.content) == {
                "model": "qwen2.5:3b"
            }
            data = {
                "capabilities": ["tools", "completion"],
                "template": "private synthetic fixture",
            }
        return httpx.Response(200, json=data)

    app = app_for(tmp_path)
    transport(app, respond)
    monkeypatch.setattr("nanobot.api.model_discovery.free_memory", lambda: 100)
    async with client_for(app) as client:
        revision = (await client.get("/config")).headers["etag"]
        assert (await client.get("/settings/status")).json()["profile"] == "configured"
        assert not calls
        result = await client.get("/settings/models", params={"model": "qwen2.5:3b"})
        data = result.json()
        assert data["models"][0] == {
            "name": "qwen2.5:3b",
            "size": 300,
            "quantization": "Q4_K_M",
            "parameters": "3B",
            "loaded": False,
        }
        assert (
            data["models"][1]["loaded"] and data["declares_tools"] and data["available_ram"] == 100
        )
        assert "private synthetic fixture" not in result.text
        saved = await patch(client, revision, model="qwen2.5:3b")
        assert saved.status_code == 200
        assert (await client.get("/settings/status")).json()["unapplied"]
        assert (
            await client.post("/config/reload", headers={"If-Match": saved.headers["etag"]})
        ).is_success
        status = (await client.get("/settings/status")).json()
        assert status["model"] == "qwen2.5:3b" and not status["unapplied"]
        assert calls == [("GET", "/api/tags"), ("GET", "/api/ps"), ("POST", "/api/show")] * 2
        client.headers.pop("Authorization")
        assert (await client.get("/settings/models")).status_code == 401
        assert len(calls) == 6


@pytest.mark.parametrize(
    "fault,code",
    [
        ("unavailable", 503),
        ("timeout", 504),
        ("malformed", 503),
        ("empty", 200),
        ("old", 200),
        ("unsupported", 200),
    ],
)
async def test_metadata_failures_do_not_replace_selection(tmp_path, fault, code):
    app = app_for(tmp_path)

    def respond(req):
        if fault == "timeout":
            raise httpx.ReadTimeout("synthetic")
        if fault == "unavailable":
            raise httpx.ConnectError("synthetic")
        if req.url.path == "/api/tags":
            data = (
                {}
                if fault == "malformed"
                else {"models": [] if fault == "empty" else [{"name": "candidate"}]}
            )
        elif req.url.path == "/api/ps":
            if fault == "old":
                return httpx.Response(404)
            data = {"models": []}
        else:
            assert req.url.path == "/api/show"
            data = {} if fault == "old" else {"capabilities": ["embedding"]}
        return httpx.Response(200, json=data)

    transport(app, respond)
    async with client_for(app) as c:
        revision = (await c.get("/config")).headers["etag"]
        r = await c.get("/settings/models?model=candidate")
        assert r.status_code == code
        if fault == "old":
            assert r.json()["models"][0]["loaded"] is None and r.json()["declares_tools"] is None
        if fault == "empty":
            assert not r.json()["models"]
        if fault == "unsupported":
            assert r.json()["declares_tools"] is False
        assert (await patch(c, revision, model="candidate")).status_code == (
            422 if code == 200 else code
        )
        assert (await c.get("/config")).headers["etag"] == revision


async def test_validation_and_stale_operator(tmp_path):
    app = app_for(tmp_path)
    async with client_for(app) as c:
        original = (await c.get("/config")).headers["etag"]
        for values in [
            {"reasoningEffort": "high"},
            {"provider": "openai"},
            {"temperature": 4},
            {"maxTokens": 40000},
            {"execution": {"contextTokens": 64, "outputTokens": 64}},
            {"execution": {"modelCalls": 0}},
            {"workspace": "relative"},
            {"workspace": str(tmp_path / "absent")},
        ]:
            assert (await patch(c, original, **values)).status_code == 422, values
        assert (
            await c.get("/settings/models", params={"model": "https://example.invalid/z"})
        ).status_code == 422
        assert (await patch(c, original, memoryWindow=4)).status_code == 200
        assert (await patch(c, original, temperature=1)).status_code == 409
        assert (await c.post("/config/reload", headers={"If-Match": original})).status_code == 409
        assert app.state.agent.memory_window != 4
        assert (await c.post("/config/reload")).is_success
        assert app.state.agent.memory_window == 4
        from nanobot.session.continuity import context

        store = app.state.history
        cid = (await c.post("/library/conversations", json={"title": "Context fixture"})).json()[
            "id"
        ]
        for label in ("oldest", "middle", "latest"):
            rid = store.begin(cid, label)
            store.finish(rid, "completed", [{"role": "assistant", "content": "Answer"}])
        _, history, *_ = context(
            store, cid, "Next question", message_limit=app.state.agent.memory_window
        )
        assert [m["content"] for m in history if m["role"] == "user"] == ["middle", "latest"]
        assert len(store.export(cid)["runs"]) == 3


async def test_workspace_restart_rebinds_owner_and_storage(tmp_path):
    second = tmp_path / "second"
    second.mkdir()
    (second / "fixture.txt").write_text("Synthetic unindexed text.")
    app = app_for(tmp_path)
    async with client_for(app) as c:
        token = c.headers["Authorization"]
        old = (await c.post("/library/conversations", json={"title": "Original fixture"})).json()[
            "id"
        ]
        revision = (await c.get("/config")).headers["etag"]
        assert (await patch(c, revision, workspace=str(second), memoryWindow=9)).is_success
        assert (await c.post("/config/reload")).json()["status"] == "restart_required"
        status = (await c.get("/settings/status")).json()
        assert status["workspace"]["name"] == "first" and status["staged_workspace"] == "second"
        assert status["restart_required"] and app.state.agent.memory_window != 9
    fresh = app_for(tmp_path)
    async with client_for(fresh) as c:
        assert (
            await c.get("/settings/status", headers={"Authorization": token})
        ).status_code == 401
        status = (await c.get("/settings/status")).json()
        assert status["workspace"]["name"] == "second" and not status["restart_required"]
        assert (
            fresh.state.agent.memory_window == 9
            and not fresh.state.approvals
            and not fresh.state.enabled
        )
        assert (await c.get("/library/conversations/" + old)).status_code == 404
        assert not fresh.state.history.conversations()
        assert [p.name for p in second.iterdir()] == ["fixture.txt"]
