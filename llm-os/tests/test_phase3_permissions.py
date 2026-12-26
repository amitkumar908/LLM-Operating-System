"""Synthetic owner, model, IPC and filesystem boundary checks on the normal entry points."""
import asyncio
import os
from dataclasses import replace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from phase2_support import FixtureProvider, client_for, configuration

from nanobot.agent.tools.base import Tool
from nanobot.agent.tools.filesystem import WriteFileTool
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.api import actions
from nanobot.config.loader import load_config, save_config
from nanobot.permissions.network import NETWORK_LIMIT, BoundedStream
from nanobot.permissions.policy import Audit, C, Decision, decide
from nanobot.permissions.workspace import LIST_LIMIT, PROCESS, Workspace
from nanobot.providers.base import LLMResponse
from nanobot.server import create_app

MARK = "synthetic-private-value-314"
ORIGIN = "http://127.0.0.1:8000"


async def proposal(client, op="create", target="note.txt", **kwargs):
    result = await client.post("/actions", json={"operation": op, "target": target, **kwargs})
    result.raise_for_status()
    return result.json()


async def choose(client, item, decision="approve", **extra):
    return await client.post(f"/actions/{item['run']}/{decision}", json={"approval": item["approval"], **extra})


async def test_pairing_admission_and_payload_limits(tmp_path):
    app = create_app(workspace=tmp_path)
    async with app.router.lifespan_context(app), httpx.AsyncClient(base_url=ORIGIN,
            transport=httpx.ASGITransport(app), headers={"Origin": ORIGIN}) as client:
        code = app.state.sessions.code
        assert (await client.get("/workspace/files")).status_code == 401
        assert (await client.post("/session", json={"code": code}, headers={"Host": "example.invalid"})).status_code == 400
        assert (await client.post("/session", json={"code": code}, headers={"Origin": "null"})).status_code == 403
        assert (await client.post("/session", json={"code": "wrong"})).status_code == 401
        paired = await client.post("/session", json={"code": code})
        client.headers["Authorization"] = "Bearer " + paired.json()["token"]
        assert (await client.post("/session", json={"code": code})).status_code == 401
        assert (await client.get("/workspace/files")).status_code == 200
        assert (await client.post("/actions", content=b"x" * 262145)).status_code == 413
        del client.headers["Origin"]
        assert (await client.post("/actions", json={})).status_code == 403
        app.state.sessions.until = 0
        assert (await client.get("/health")).status_code == 401


async def test_real_workspace_stays_read_only(tmp_path):
    file = tmp_path / "note.txt"
    file.write_text("original")
    async with client_for(create_app(workspace=tmp_path)) as client:
        for op, extra in (("create", {"content": "new"}), ("edit", {"content": "new"}),
                          ("rename", {"destination": "new.txt"}), ("send", {})):
            res = await client.post("/actions", json={"operation": op, "target": file.name, **extra})
            assert res.status_code == 403
        previews = [e for e in (await client.get("/audit")).json() if e["resource"] == "preview"]
        assert len(previews) == 4 and all(e["result"] == "failed" and e["decision"] == "deny" for e in previews)
    assert file.read_text() == "original" and list(tmp_path.iterdir()) == [file]


async def test_exact_preview_and_atomic_single_use(monkeypatch):
    app = create_app(rehearsal=True)
    apply = Mock(wraps=actions.apply_file)
    monkeypatch.setattr(actions, "apply_file", apply)
    async with client_for(app) as client:
        root = app.state.workspace
        item = await proposal(client, content="first")
        assert item["before"] == "" and item["after"] == "first" and item["after_bytes"] == 5
        assert not list(root.iterdir())
        assert (await choose(client, item, content="other")).status_code == 422
        assert not list(root.iterdir())
        results = await asyncio.gather(choose(client, item), choose(client, item))
        assert sorted(r.status_code for r in results) == [200, 409] and apply.call_count == 1
        assert (root / "note.txt").read_bytes() == b"first"
        edit = await proposal(client, "edit", content="second")
        assert (edit["before"], edit["after"]) == ("first", "second")
        assert edit["change"] == {"offset": 0, "removed": "first", "inserted": "second"}
        assert (await choose(client, edit)).status_code == 200
        rename = await proposal(client, "rename", destination="done.txt")
        assert (await choose(client, rename)).status_code == 200
        assert [p.name for p in root.iterdir()] == ["done.txt"] and (root / "done.txt").read_bytes() == b"second"
    assert not root.exists()


@pytest.mark.parametrize("decision", ["reject", "cancel", "expired", "stale", "owner", "workspace"])
async def test_invalidated_approval_has_no_effect(decision, monkeypatch, tmp_path):
    app = create_app(rehearsal=True)
    apply = Mock()
    monkeypatch.setattr(actions, "apply_file", apply)
    async with client_for(app) as client:
        note = app.state.workspace / "note.txt"
        note.write_text("original")
        item = await proposal(client, "edit", content="updated")
        if decision == "expired":
            app.state.approvals[item["run"]] = replace(app.state.approvals[item["run"]], expires=0)
        elif decision == "stale":
            note.write_text("different")
        elif decision == "owner":
            app.state.sessions.owner = "another-session"
        elif decision == "workspace":
            app.state.boundary = Workspace(tmp_path)
        else:
            assert (await choose(client, item, decision)).status_code == 200
        assert (await choose(client, item)).status_code in {409, 410}
        apply.assert_not_called()
        assert note.read_text() == ("different" if decision == "stale" else "original")


async def test_restart_revokes_session_and_action():
    app = create_app(rehearsal=True)
    async with client_for(app) as client:
        item = await proposal(client, content="initial")
        prior = client.headers["Authorization"]
    async with client_for(app) as client:
        assert (await client.get("/audit", headers={"Authorization": prior})).status_code == 401
        assert (await choose(client, item)).status_code == 409
        assert list(app.state.workspace.iterdir()) == []


@pytest.mark.parametrize("capability", [C.FILE_DELETE, C.NETWORK_ACCESS, C.PROCESS_EXECUTION,
                                         C.MESSAGE_SEND, C.EXTERNAL_UPLOAD, C.UNKNOWN, "unlisted"])
def test_denied_for_all_principals(capability):
    for operator in (True, False):
        assert decide(capability, operator=operator, rehearsal=True, connected=True) == Decision.DENY


async def test_direct_hidden_and_unknown_tools_stop_before_effect(tmp_path):
    writer = WriteFileTool(workspace=tmp_path, allowed_dir=tmp_path)
    writer._execute = AsyncMock()
    registry = ToolRegistry()
    assert "denied" in await writer.execute(path="new.txt", content=MARK)
    registry.register(writer)
    assert "denied" in await registry.get("write_file").execute(path="new.txt", content=MARK)
    assert "denied" in await registry.execute("write_file", {"path": "new.txt", "content": MARK})
    assert "Error" in await registry.execute("unregistered", {})
    writer._execute.assert_not_awaited()
    assert not list(tmp_path.iterdir())
    assert MARK not in str(registry.audit.snapshot())


def test_path_forms_private_files_and_resource_limits(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    folder = root / "inside"
    folder.mkdir()
    file = folder / "note.txt"
    file.write_bytes(b"ok")
    ws = Workspace(root)
    assert ws.read(str(file), 4) == ws.read("inside\\note.txt", 4) == b"ok"
    if os.name == "nt":
        assert ws.read("INSIDE/NOTE.txt", 4) == b"ok"
    for name in ("../outside.txt", ".env", "credentials.json", "note.txt:stream", "CON", "thing."):
        with pytest.raises(PermissionError):
            ws.path(name, missing=True)
    with pytest.raises(FileNotFoundError):
        ws.path("missing")
    outside = tmp_path / "private.txt"
    outside.write_bytes(b"private")
    os.link(outside, root / "alias.txt")
    with pytest.raises(PermissionError):
        ws.read("alias.txt", 64)
    assert outside.read_bytes() == b"private"
    file.write_bytes(b"x" * (PROCESS + 1))
    with pytest.raises(ValueError):
        ws.read("inside/note.txt", PROCESS)
    for i in range(LIST_LIMIT):
        (folder / f"{i}.txt").touch()
    with pytest.raises(ValueError):
        ws.entries("inside")
    root.rename(tmp_path / "old")
    root.mkdir()
    with pytest.raises(PermissionError):
        ws.entries("")


def test_linked_directory_excluded(tmp_path):
    root, other = tmp_path / "root", tmp_path / "other"
    root.mkdir()
    other.mkdir()
    link = root / "linked"
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(other), str(link))
    else:
        link.symlink_to(other, target_is_directory=True)
    ws = Workspace(root)
    with pytest.raises(PermissionError):
        ws.path("linked")
    assert ws.entries("") == []


async def test_model_failure_redacted_and_marked_failed(tmp_path):
    model = FixtureProvider()
    model.chat = AsyncMock(return_value=LLMResponse(content=MARK, finish_reason="error"))
    async with client_for(create_app(workspace=tmp_path, local_provider=model)) as client:
        response = await client.post("/execute", json={"prompt": "fixture"})
        assert response.status_code == 503 and MARK not in response.text
        audit = await client.get("/audit")
        assert MARK not in audit.text
        assert any(e["capability"] == "local_model" and e["result"] == "failed" for e in audit.json())
        model.chat.assert_awaited_once()


async def test_secret_storage_and_public_projection(tmp_path):
    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = MARK
    cfg.channels.whatsapp.bridge_token = MARK + "-bridge"
    path = tmp_path / "config.json"
    save_config(cfg, path)
    assert MARK.encode() not in path.read_bytes()
    app = create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                     config_writer=lambda value: save_config(value, path), provider_factory=lambda _: FixtureProvider())
    async with client_for(app) as client:
        public = await client.get("/config")
        assert MARK[:8] not in public.text and str(tmp_path) not in public.text
        assert public.json()["providers"]["openai"] == {"configured": True}
        assert (await client.put("/config", json={"patch": {"agents": {"defaults": {"temperature": 1}}}})).is_success
        denied = await client.put("/config", json={"patch": {"tools": {"mcpServers": {MARK: {}}}}})
        assert denied.status_code == 422 and MARK not in denied.text
        assert (await client.get("/workspace/files/read", params={"path": path.name})).status_code == 403
        assert MARK not in (await client.get("/audit")).text
    restored = load_config(path, strict=True)
    assert restored.providers.openai.api_key == MARK and restored.channels.whatsapp.bridge_token == MARK + "-bridge"


async def test_connector_opt_in_narrow_call_and_cleanup(tmp_path):
    closed = []

    class Status(Tool):
        name = "mcp_local_status_status"
        description = "Fixture readiness"
        parameters = {"type": "object", "properties": {}}
        _execute = AsyncMock(return_value="ready")

    status = Status()
    async def connect(config, registry, resources):
        cfg = config["local_status"]
        assert cfg.args[0] == "-I" and set(cfg.env) <= {"WINDIR", "SYSTEMROOT"}
        registry.register(status)
        resources.callback(closed.append, True)
        return {"local_status": "connected"}

    connector = AsyncMock(side_effect=connect)
    app = create_app(workspace=tmp_path, local_provider=FixtureProvider(), connector=connector)
    async with client_for(app) as client:
        item = await proposal(client, "enable", "local-status")
        connector.assert_not_awaited()
        assert (await choose(client, item)).is_success
        assert await app.state.agent.tools.execute(status.name, {}) == "ready"
        assert "denied" in await status.execute(document=MARK)
        status._execute.assert_awaited_once_with()
    assert closed == [True]


async def test_cloud_requires_two_decisions_and_never_retries(tmp_path, monkeypatch):
    from fastapi import HTTPException

    from nanobot.permissions import integrations

    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = MARK
    (tmp_path / "note.txt").write_text("fixture document")
    transfer = AsyncMock(side_effect=HTTPException(502, "Delivery uncertain"))
    monkeypatch.setattr(integrations, "send_document", transfer)
    app = create_app(configured=True, config_reader=lambda: cfg, provider_factory=lambda _: FixtureProvider())
    async with client_for(app) as client:
        rejected = await client.post("/actions", json={"operation": "send", "target": "note.txt"})
        assert rejected.status_code == 403
        assert (await choose(client, await proposal(client, "enable", "cloud"))).is_success
        item = await proposal(client, "send", "note.txt")
        assert item["after"] == "fixture document" and "api.openai.com" in item["consequence"]
        transfer.assert_not_awaited()
        assert (await choose(client, item)).status_code == 502
        assert (await choose(client, item)).status_code == 409
        transfer.assert_awaited_once_with(app.state, "fixture document", MARK)
        assert MARK not in (await client.get("/audit")).text


async def test_network_byte_limit_and_audit_retention():
    stream = BoundedStream(httpx.ByteStream(b"x" * (NETWORK_LIMIT + 1)))
    with pytest.raises(ValueError):
        async for _ in stream:
            pytest.fail("Oversized response escaped")
    audit = Audit()
    for _ in range(520):
        with pytest.raises(PermissionError), audit.operation(C.UNKNOWN, Decision.DENY):
            pytest.fail("Denied operation ran")
    assert len(audit.snapshot()) == 512


async def test_cancelled_transfer_cannot_be_consumed_again(tmp_path, monkeypatch):
    from nanobot.permissions import integrations

    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = MARK
    (tmp_path / "note.txt").write_text("fixture")
    entered = asyncio.Event()

    async def interrupted(*args):
        entered.set()
        await asyncio.Future()

    transfer = AsyncMock(side_effect=interrupted)
    monkeypatch.setattr(integrations, "send_document", transfer)
    app = create_app(configured=True, config_reader=lambda: cfg, provider_factory=lambda _: FixtureProvider())
    async with client_for(app) as client:
        assert (await choose(client, await proposal(client, "enable", "cloud"))).is_success
        item = await proposal(client, "send", "note.txt")
        task = asyncio.create_task(choose(client, item))
        await asyncio.wait_for(entered.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert (await choose(client, item)).status_code == 409
        transfer.assert_awaited_once()
        assert (tmp_path / "note.txt").read_text() == "fixture"


@pytest.mark.parametrize("scenario", ["success", "redirect", "tls", "oversize"])
async def test_transfer_uses_fixed_verified_transport(tmp_path, monkeypatch, scenario):
    import json
    from types import SimpleNamespace

    from fastapi import HTTPException

    from nanobot.permissions import integrations

    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = MARK
    options, calls = [], []
    client_type = httpx.AsyncClient

    def handle(request):
        calls.append(request)
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer " + MARK
        data = json.loads(request.content)
        assert data["messages"] == [{"role": "user", "content": "allowed text"}]
        if scenario == "tls":
            raise httpx.ConnectError("fixture certificate failure")
        if scenario == "redirect":
            return httpx.Response(307, headers={"location": "https://example.invalid/"})
        payload = b"x" * 128001 if scenario == "oversize" else b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'
        return httpx.Response(200, stream=httpx.ByteStream(payload))

    def client(**kwargs):
        options.append(kwargs)
        return client_type(**{**kwargs, "transport": httpx.MockTransport(handle)})

    monkeypatch.setattr(integrations.httpx, "AsyncClient", client)
    state = SimpleNamespace(config_reader=lambda: cfg, enabled={"cloud"})
    if scenario == "success":
        assert await integrations.send_document(state, "allowed text", MARK) == "ok"
    else:
        with pytest.raises(HTTPException) as exc:
            await integrations.send_document(state, "allowed text", MARK)
        assert exc.value.status_code == 502 and MARK not in exc.value.detail
    assert len(calls) == len(options) == 1
    assert options[0].get("verify", True) is True and options[0]["trust_env"] is options[0]["follow_redirects"] is False


async def test_failed_optional_activation_unwinds_and_is_reported(tmp_path):
    closed = []
    async def broken(config, registry, resources):
        resources.callback(closed.append, True)
        raise RuntimeError(MARK)

    app = create_app(workspace=tmp_path, local_provider=FixtureProvider(), connector=broken)
    async with client_for(app) as client:
        item = await proposal(client, "enable", "local-status")
        result = await choose(client, item)
        assert result.status_code == 503 and MARK not in result.text
        assert (await choose(client, item)).status_code == 409 and closed == [True]
        assert "local-status" not in app.state.enabled
        assert (await client.get("/health")).json()["connectors"]["local_status"] == "unavailable"
        assert MARK not in (await client.get("/audit")).text


async def test_owner_rotation_invalidates_receipts_even_for_same_workspace():
    app = create_app(rehearsal=True)
    async with client_for(app) as first:
        item = await proposal(first, content=MARK)
        from phase2_support import paired_client
        async with paired_client(app) as second:
            assert (await choose(second, item)).status_code == 409
            assert (await choose(first, item)).status_code == 401
            assert not list(app.state.workspace.iterdir())


async def test_tool_arguments_and_model_thoughts_absent_from_logs_and_progress(tmp_path):
    from loguru import logger

    from nanobot.agent.loop import AgentLoop
    from nanobot.bus.queue import MessageBus
    from nanobot.providers.base import ToolCallRequest

    provider = FixtureProvider()
    provider.chat = AsyncMock(side_effect=[
        LLMResponse(content=MARK, reasoning_content=MARK, tool_calls=[ToolCallRequest("fixture", "exec", {"command": MARK})]),
        LLMResponse(content="finished"),
    ])
    loop = AgentLoop(MessageBus(), provider, tmp_path)
    progress = AsyncMock()
    events = []
    handle = logger.add(lambda event: events.append(str(event)))
    try:
        with pytest.raises(RuntimeError, match="denied"):
            await loop.process_direct(MARK, on_progress=progress)
    finally:
        logger.remove(handle)
    assert progress.await_count > 0
    assert MARK not in str(progress.await_args_list) + str(events) + str(loop.tools.audit.snapshot())
    assert not list(tmp_path.iterdir())


async def test_offline_owner_can_store_cloud_key_without_activating_model(tmp_path):
    cfg = configuration(tmp_path)
    path = tmp_path / "config.json"
    save_config(cfg, path)
    app = create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                     config_writer=lambda value: save_config(value, path))
    async with client_for(app) as client:
        result = await client.put("/config", json={"patch": {"providers": {"openai": {"apiKey": MARK}}}})
        assert result.is_success and MARK.encode() not in path.read_bytes()
        assert load_config(path, strict=True).providers.openai.api_key == MARK
        assert not (await client.get("/health")).json()["agent_ready"] and not app.state.enabled


async def test_denied_tool_cannot_be_reported_as_model_success(tmp_path):
    from nanobot.providers.base import ToolCallRequest
    provider = FixtureProvider()
    provider.chat = AsyncMock(side_effect=[
        LLMResponse(content=None, tool_calls=[ToolCallRequest("fixture", "write_file", {"path": "new.txt", "content": MARK})]),
        LLMResponse(content="I wrote the file"),
    ])
    app = create_app(workspace=tmp_path, local_provider=provider)
    async with client_for(app) as client:
        outcome = await client.post("/execute", json={"prompt": "fixture"})
        assert outcome.status_code == 403 and not list(tmp_path.iterdir())
        provider.chat.assert_awaited_once()
        (tmp_path / "note.txt").write_text("Error is a word in this document.")
        result = await app.state.agent.tools.execute("read_file", {"path": "note.txt"})
        assert type(result) is str and result == "Error is a word in this document."
