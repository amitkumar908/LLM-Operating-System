"""Phase 1 acceptance checks using disposable files and an in-process model transport."""

import asyncio
import socket
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
import pytest
import pytest_asyncio
from phase2_support import paired_client

import server
from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.api import application
from nanobot.config.schema import Config, MCPServerConfig
from nanobot.providers.custom_provider import CustomProvider
from nanobot.providers.openai_codex_provider import OpenAICodexProvider


@pytest_asyncio.fixture
async def offline(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail("Unexpected network connection or configured profile access")

    # Windows creates a loopback socket pair while initializing its event loop.
    with monkeypatch.context() as scoped:
        scoped.setattr(socket.socket, "connect", deny)
        scoped.setattr(socket.socket, "connect_ex", deny)
        scoped.setattr(socket, "getaddrinfo", deny)
        scoped.setattr(application, "connect_mcp_servers", deny)
        scoped.setattr(application, "read_config", deny)
        scoped.delenv("LLM_OS_LOCAL_MODEL", raising=False)
        scoped.delenv("LLM_OS_WORKSPACE", raising=False)
        yield


async def test_offline_default_needs_no_model_or_credentials(offline):
    app = server.create_app()
    async with app.router.lifespan_context(app):
        root = app.state.workspace
        async with paired_client(app) as client:
            health = await client.get("/health")
            scoped = await client.get("/health?workspace=true")
            assert scoped.json()["workspace"] == {"available": True, "name": root.name}
            assert str(root) not in str(scoped.json()["workspace"])
            assert health.json() == {
                "status": "ok", "profile": "local-read-only", "agent_ready": False,
                "model": None, "bus_routing": False, "connectors": {},
            }
            assert (await client.get("/workspace/files")).json()["entries"] == []
            assert (await client.post("/execute", json={"prompt": "Read the note"})).status_code == 503
            assert (await client.get("/config")).status_code == 404
            assert (await client.post("/config/reload")).status_code == 404
            assert (await client.get("/auth/google/status")).status_code == 404
    assert not root.exists()


async def test_readiness_masks_unavailable_workspace_name(tmp_path, offline):
    folder = tmp_path / "Harbor survey"
    folder.mkdir()
    app = server.create_app(workspace=folder)
    async with app.router.lifespan_context(app):
        async with paired_client(app) as client:
            folder.rename(tmp_path / "moved")
            info = (await client.get("/health?workspace=true")).json()
            assert info["workspace"] == {"available": False, "name": None}


async def test_local_read_round_trip_through_provider_protocol(tmp_path, offline):
    import json

    workspace = tmp_path / "workspace with spaces"
    workspace.mkdir()
    note = workspace / "note.txt"
    note.write_text("A real local observation.", encoding="utf-8")
    outside = tmp_path / "separate-note.txt"
    outside.write_text("Separate workspace content.", encoding="utf-8")
    calls = []

    def model_response(request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) == 1:
            assert {tool["function"]["name"] for tool in body["tools"]} == {"read_file"}
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "read1", "type": "function", "function": {
                    "name": "read_file", "arguments": json.dumps({"path": "note.txt"}),
                },
            }]}
            reason = "tool_calls"
        else:
            assert not body.get("tools")
            observation = body["messages"][-1]
            assert observation["role"] == "tool" and observation["tool_call_id"] == "read1"
            assert observation["content"] == note.read_text(encoding="utf-8")
            message = {"role": "assistant", "content": observation["content"]}
            reason = "stop"
        return httpx.Response(200, json={
            "id": "test", "object": "chat.completion", "created": 1, "model": "fixture",
            "choices": [{"index": 0, "message": message, "finish_reason": reason}],
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(model_response)) as transport:
        provider = CustomProvider(default_model="fixture", http_client=transport)
        app = server.create_app(workspace=workspace, local_provider=provider)
        async with app.router.lifespan_context(app):
            async with paired_client(app) as client:
                assert (await client.get("/health")).json()["agent_ready"]
                assert (await client.get("/workspace/files/read", params={"path": "note.txt"})).text == note.read_text()
                denied = await client.get("/workspace/files/read", params={"path": str(outside)})
                assert denied.status_code == 403
                tool_result = await app.state.agent.tools.execute("read_file", {"path": str(outside)})
                assert "denied" in tool_result and outside.read_text() not in tool_result
                response = await client.post("/execute", json={"prompt": "Read note.txt"})
                assert response.status_code == 200
                assert response.json()["response"] == note.read_text()
    assert len(calls) == 2
    assert list(workspace.iterdir()) == [note]


async def test_browser_returns_portable_paths_and_handles_unreadable_folder(tmp_path, offline):
    folder = tmp_path / "project"
    folder.mkdir()
    (folder / "note.txt").write_text("ok", encoding="utf-8")
    app = server.create_app(workspace=tmp_path)
    async with app.router.lifespan_context(app):
        async with paired_client(app) as client:
            response = await client.get("/workspace/files", params={"path": "project"})
            assert response.json()["entries"][0]["path"] == "project/note.txt"
            with patch("nanobot.permissions.workspace.os.scandir", side_effect=PermissionError):
                denied = await client.get("/workspace/files", params={"path": "project"})
            assert denied.status_code == 403
            assert (await client.get("/health")).status_code == 200


async def test_text_preview_reads_a_bounded_prefix(tmp_path, offline, monkeypatch):
    limit = 1_048_576
    note = tmp_path / "large.txt"
    note.write_bytes(b"x" * (limit + 2))
    sizes = []
    original = Path.open

    class Observed:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def fileno(self):
            return self.stream.fileno()

        def read(self, size=-1):
            sizes.append(size)
            return self.stream.read(size)

    def opening(path, *args, **kwargs):
        stream = original(path, *args, **kwargs)
        return Observed(stream) if path == note else stream

    monkeypatch.setattr(Path, "open", opening)
    app = server.create_app(workspace=tmp_path)
    async with app.router.lifespan_context(app):
        async with paired_client(app) as client:
            result = await client.get("/workspace/files/read", params={"path": "large.txt"})
            assert result.status_code == 200 and result.text.startswith("x" * limit)
            assert "truncated" in result.text[limit:]
            assert sizes == [limit + 1]


async def test_only_explicit_mcp_servers_are_considered(monkeypatch):
    monkeypatch.setitem(sys.modules, "mcp", None)
    registry = ToolRegistry()
    async with AsyncExitStack() as stack:
        assert await connect_mcp_servers({}, registry, stack) == {}
        status = await connect_mcp_servers({"calendar": MCPServerConfig()}, registry, stack)
    assert status == {"calendar": "missing mcp extra"}
    assert registry.tool_names == []


async def test_connector_failure_is_isolated_and_healthy_tools_close(monkeypatch):
    import nanobot.agent.tools.mcp as connectors

    closed = []

    @asynccontextmanager
    async def transport(name):
        try:
            async with asyncio.TaskGroup() as group:
                if name == "unavailable":
                    async def fail():
                        raise ConnectionError("fixture offline")
                    group.create_task(fail())
                yield
        finally:
            closed.append(name)

    async def open_session(cfg, resources):
        await resources.enter_async_context(transport(cfg.command))
        if cfg.command == "unavailable":
            await asyncio.Event().wait()
        definition = SimpleNamespace(name="note", description="Read a fixture", inputSchema={})
        return SimpleNamespace(initialize=AsyncMock(), list_tools=AsyncMock(return_value=SimpleNamespace(tools=[definition])))

    monkeypatch.setattr(connectors, "_open_session", open_session)
    registry = ToolRegistry()
    configs = {name: MCPServerConfig(command=name) for name in ("unavailable", "healthy")}
    async with AsyncExitStack() as stack:
        status = await asyncio.wait_for(connect_mcp_servers(configs, registry, stack), timeout=3)
        assert status == {"unavailable": "unavailable", "healthy": "connected"}
        assert registry.tool_names == ["mcp_healthy_note"]
    assert sorted(closed) == ["healthy", "unavailable"] and registry.tool_names == []


async def test_configured_boot_names_failed_connector(tmp_path, monkeypatch):
    from nanobot.providers.base import LLMProvider

    config = Config()
    config.agents.defaults.workspace = str(tmp_path)
    config.tools.mcp_servers = {"calendar": MCPServerConfig()}
    monkeypatch.setattr(application, "read_config", lambda: config)
    monkeypatch.setattr(application, "make_provider", lambda config: Mock(spec=LLMProvider))
    monkeypatch.setitem(sys.modules, "mcp", None)
    app = server.create_app(configured=True)
    async with app.router.lifespan_context(app):
        async with paired_client(app) as client:
            health = (await client.get("/health")).json()
            assert health["agent_ready"] and health["connectors"] == {"legacy": "disabled"}


async def test_configured_boot_without_model_keeps_connectors_inactive(tmp_path, monkeypatch):
    config = Config()
    config.agents.defaults.workspace = str(tmp_path)
    config.tools.mcp_servers = {"calendar": MCPServerConfig()}
    monkeypatch.setattr(application, "read_config", lambda: config)
    connect = Mock(side_effect=AssertionError("Connector should stay inactive"))
    monkeypatch.setattr(application, "connect_mcp_servers", connect)
    app = server.create_app(configured=True)
    async with app.router.lifespan_context(app):
        async with paired_client(app) as client:
            health = (await client.get("/health")).json()
            assert not health["agent_ready"]
            assert health["connectors"] == {"legacy": "disabled"}
    connect.assert_not_called()


async def test_codex_rejects_invalid_certificate_after_one_verified_attempt(monkeypatch):
    import nanobot.providers.openai_codex_provider as codex

    monkeypatch.setattr(codex, "get_codex_token", lambda: SimpleNamespace(account_id="test", access="fixture"))
    with patch.object(codex.httpx, "AsyncClient") as client:
        connection = client.return_value.__aenter__.return_value
        connection.stream = Mock(side_effect=httpx.ConnectError("CERTIFICATE_VERIFY_FAILED"))
        response = await OpenAICodexProvider().chat([{"role": "user", "content": "hello"}])
    assert response.finish_reason == "error"
    client.assert_called_once_with(timeout=60.0, verify=True)
    connection.stream.assert_called_once()
