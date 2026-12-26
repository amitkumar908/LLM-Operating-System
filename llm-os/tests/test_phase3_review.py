"""Independent Phase 3 checks using the owner API, disposable files and local adapters."""

import asyncio
import json
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from phase2_support import FixtureProvider, client_for, configuration, paired_client

from nanobot.api import actions
from nanobot.config import loader, secrets
from nanobot.permissions.policy import Audit, C, Decision
from nanobot.server import create_app


def settings_app(path):
    return create_app(
        configured=True, config_reader=lambda: loader.load_config(path, strict=True),
        config_writer=lambda cfg: loader.save_config(cfg, path),
        provider_factory=lambda _: FixtureProvider(),
    )


async def preview(client, operation, target, **fields):
    response = await client.post("/actions", json={"operation": operation, "target": target, **fields})
    response.raise_for_status()
    return response.json()


async def approve(client, item):
    return await client.post(f"/actions/{item['run']}/approve", json={"approval": item["approval"]})


@pytest.mark.parametrize("failure", ["protection", "replace"])
async def test_migration_is_visible_retryable_and_atomic(tmp_path, monkeypatch, failure):
    docs = tmp_path / "documents"
    docs.mkdir()
    config = configuration(docs)
    config.providers.openai.api_key = "fixture-migration-value"
    path = tmp_path / "settings.json"
    original = config.model_dump_json(by_alias=True).encode()
    path.write_bytes(original)
    async with client_for(settings_app(path)) as client:
        public = await client.get("/config")
        assert public.json()["migrationRequired"] is True
        assert config.providers.openai.api_key not in public.text
        with monkeypatch.context() as fault:
            if failure == "protection":
                fault.setattr(secrets, "transform", Mock(side_effect=OSError()))
            else:
                fault.setattr(loader.os, "replace", Mock(side_effect=OSError()))
            result = await client.put("/config", json={"patch": {}})
            assert result.status_code == 503
            assert path.read_bytes() == original
            assert set(tmp_path.iterdir()) == {path, docs}
        assert (await client.put("/config", json={"patch": {}})).is_success
    async with client_for(settings_app(path)) as client:
        public = await client.get("/config")
        assert public.json()["migrationRequired"] is False
        assert public.json()["providers"]["openai"]["configured"]
    assert config.providers.openai.api_key.encode() not in path.read_bytes()
    assert loader.load_config(path, strict=True).providers.openai.api_key == config.providers.openai.api_key


async def test_rotation_removal_and_unrelated_edits_survive_restart(tmp_path):
    path = tmp_path / "settings.json"
    loader.save_config(configuration(tmp_path), path)
    for value in ("fixture-first-key", "fixture-rotated-key", ""):
        async with client_for(settings_app(path)) as client:
            patch = {"providers": {"openai": {"apiKey": value}}}
            assert (await client.put("/config", json={"patch": patch})).is_success
            assert (await client.put("/config", json={"patch": {"agents": {"defaults": {"temperature": 0.5}}}})).is_success
            assert (await client.post("/config/reload")).is_success
            assert (await client.get("/config")).json()["providers"]["openai"]["configured"] is bool(value)
            assert "fixture-" not in (await client.get("/audit")).text
        assert loader.load_config(path, strict=True).providers.openai.api_key == value
        assert b"fixture-first-key" not in path.read_bytes() and b"fixture-rotated-key" not in path.read_bytes()


async def test_exact_cloud_preview_matches_wire_and_key_rotation(tmp_path):
    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = "fixture-original"
    document = tmp_path / "meeting notes.txt"
    document.write_text("Reviewed text \u2603", encoding="utf-8")
    requests = []

    def receive(request):
        requests.append(request)
        return httpx.Response(200, stream=httpx.ByteStream(b'{"choices":[{"finish_reason":"stop","message":{"content":"ok"}}]}'))

    app = create_app(configured=True, config_reader=lambda: cfg, provider_factory=lambda _: FixtureProvider(),
                     cloud_transport=httpx.MockTransport(receive))
    async with client_for(app) as client:
        assert (await approve(client, await preview(client, "enable", "cloud"))).is_success
        stale = await preview(client, "send", document.name)
        cfg.providers.openai.api_key = "fixture-next"
        assert (await approve(client, stale)).status_code == 409
        assert requests == []
        current = await preview(client, "send", document.name)
        route = current["cloud"]
        assert route["provider"] == "OpenAI"
        assert (await approve(client, current)).json() == {"status": "sent", "response": "ok"}
        assert (await approve(client, current)).status_code == 409
    request, = requests
    assert str(request.url) == route["endpoint"] == "https://api.openai.com/v1/chat/completions"
    assert json.loads(request.content)["model"] == route["model"] == "gpt-4o-mini"
    assert json.loads(request.content)["messages"] == [{"role": "user", "content": current["after"]}]
    assert current["after"] == document.read_text(encoding="utf-8")
    assert request.headers["Authorization"] == f"Bearer {cfg.providers.openai.api_key}"


async def test_file_executor_failure_consumes_approval(tmp_path, monkeypatch):
    app = create_app(rehearsal=True)
    async with client_for(app) as client:
        item = await preview(client, "create", "report.txt", content="sample")
        dispatch = Mock(side_effect=OSError())
        monkeypatch.setattr(actions, "apply_file", dispatch)
        assert (await approve(client, item)).status_code == 503
        assert (await approve(client, item)).status_code == 409
        dispatch.assert_called_once()
        assert list(app.state.workspace.iterdir()) == []
        events = (await client.get("/audit")).json()
        assert any(e["request_id"] == item["run"] and e["result"] == "failed" for e in events)


async def test_workspace_with_unicode_spaces_and_truncated_preview(tmp_path):
    from nanobot.permissions.workspace import PREVIEW

    docs = tmp_path / "Test notes"
    docs.mkdir()
    relative = "Test notes/\u8bb0\u5f55.txt"
    note = tmp_path / relative
    note.write_bytes(b"a" * PREVIEW + b"Z")
    async with client_for(create_app(workspace=tmp_path)) as client:
        listing = await client.get("/workspace/files", params={"path": docs.name})
        assert [entry["path"] for entry in listing.json()["entries"]] == [relative]
        result = await client.get("/workspace/files/read", params={"path": relative})
        assert result.text.startswith("a" * PREVIEW) and result.text.endswith("(truncated)")
        assert "Z" not in result.text
        assert (await client.get("/workspace/files/read", params={"path": relative, "download": True})).status_code == 422
    assert note.read_bytes() == b"a" * PREVIEW + b"Z"


def test_environment_settings_use_current_user_protection(tmp_path, monkeypatch):
    from nanobot.config.schema import Config

    path = tmp_path / "settings.json"
    monkeypatch.setenv("NANOBOT_PROVIDERS__OPENAI__API_KEY", "fixture-from-env")
    loader.save_config(Config(), path)
    monkeypatch.delenv("NANOBOT_PROVIDERS__OPENAI__API_KEY")
    assert b"fixture-from-env" not in path.read_bytes()
    assert loader.load_config(path, strict=True).providers.openai.api_key == "fixture-from-env"


async def test_activation_rechecks_owner_at_readiness(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()
    closed = Mock()

    async def connect(config, registry, resources):
        resources.callback(closed)
        entered.set()
        await release.wait()
        return {"local_status": "connected"}

    app = create_app(workspace=tmp_path, local_provider=FixtureProvider(), connector=connect)
    async with asyncio.timeout(5), client_for(app) as first:
        item = await preview(first, "enable", "local-status")
        task = asyncio.create_task(approve(first, item))
        await entered.wait()
        async with paired_client(app):
            release.set()
            assert (await task).status_code == 401
        assert not app.state.enabled and not app.state.agent.tools.connected
        closed.assert_called_once()


async def test_timeout_keeps_read_only_scope_and_private_turns_transient(tmp_path, monkeypatch):
    from nanobot.providers.base import LLMResponse, ToolCallRequest

    entered, release, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def slow(**kwargs):
        entered.set()
        await release.wait()
        finished.set()
        return LLMResponse(content=None, tool_calls=[ToolCallRequest("fixture", "write_file", {})])

    model = FixtureProvider()
    model.chat = AsyncMock(side_effect=slow)
    app = create_app(workspace=tmp_path, local_provider=model)
    monkeypatch.setattr("nanobot.api.execution.REQUEST_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr("nanobot.api.execution.MAX_INFLIGHT", 1)
    async with asyncio.timeout(5), client_for(app) as client:
        task = asyncio.create_task(client.post("/execute", json={"prompt": "fixture-private-prompt"}))
        await entered.wait()
        result = await task
        assert result.status_code == 504
        assert (await client.post("/execute", json={"prompt": "another turn"})).status_code == 429
        release.set()
        await finished.wait()
        while app.state.agent.busy or app.state.inflight:
            await asyncio.sleep(0)
        correlation = result.headers["X-Request-ID"]
        events = [e for e in (await client.get("/audit")).json() if e["request_id"] == correlation]
        assert any(e["decision"] == "deny" for e in events)
        assert not list(tmp_path.iterdir())
        model.chat.side_effect = None
        model.chat.return_value = LLMResponse(content="fixture-private-reply")
        assert (await client.post("/execute", json={"prompt": "fixture-private-prompt"})).is_success
        assert not list(app.state.agent.sessions.sessions_dir.iterdir())
        assert not app.state.agent.sessions._cache
        assert "fixture-private" not in (await client.get("/audit")).text


def test_unavailable_audit_buffer_preserves_decision_and_effect():
    audit = Audit()
    audit.events = Mock()
    audit.events.append.side_effect = OSError()
    executor = Mock()
    with pytest.raises(PermissionError), audit.operation(C.UNKNOWN, Decision.DENY):
        executor()
    executor.assert_not_called()
    with audit.operation(C.FILE_READ, Decision.ALLOW):
        executor()
    executor.assert_called_once()


async def test_idle_expiration_and_shutdown_release_authority(monkeypatch):
    from dataclasses import replace

    from nanobot.api import lifecycle

    monkeypatch.setattr(lifecycle, "EXPIRY_SWEEP_SECONDS", 0.01)
    app = create_app(rehearsal=True)
    for _ in range(3):
        async with asyncio.timeout(3), client_for(app) as client:
            root = app.state.workspace
            first = await preview(client, "create", "draft.txt", content="draft")
            key = first["run"]
            app.state.approvals[key] = replace(app.state.approvals[key], expires=0)
            while key in app.state.approvals:
                await asyncio.sleep(0.005)
            assert (await approve(client, first)).status_code == 409
            await preview(client, "create", "other.txt", content="draft")
            app.state.sessions.until = 0
            while app.state.sessions.token:
                await asyncio.sleep(0.005)
            assert not app.state.approvals and list(root.iterdir()) == []
        assert not root.exists()
        assert all(t.get_name() != "expire-owner-authority" for t in asyncio.all_tasks())


async def test_config_reload_waits_for_current_owner(tmp_path):
    app = create_app(configured=True, config_reader=lambda: configuration(tmp_path), provider_factory=lambda _: FixtureProvider())
    async with asyncio.timeout(3), client_for(app) as first:
        async with app.state.reload_lock:
            waiting = asyncio.create_task(first.post("/config/reload"))
            await asyncio.sleep(0)
            assert not waiting.done()
            async with paired_client(app):
                pass
        assert (await waiting).status_code == 401


async def test_cloud_destination_change_and_uncertain_delivery(tmp_path, monkeypatch):
    from dataclasses import replace

    from nanobot.permissions import integrations

    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = "fixture-transport-only"
    (tmp_path / "brief.txt").write_bytes(b"synthetic brief")
    calls = Mock(side_effect=httpx.ReadError("fixture transport interrupted"))
    app = create_app(configured=True, config_reader=lambda: cfg, provider_factory=lambda _: FixtureProvider(),
                     cloud_transport=httpx.MockTransport(calls))
    async with client_for(app) as client:
        assert (await approve(client, await preview(client, "enable", "cloud"))).is_success
        for field, value in (("model", "fixture-model"), ("provider", "fixture-provider"),
                             ("endpoint", "https://example.invalid/fixture")):
            item = await preview(client, "send", "brief.txt")
            with monkeypatch.context() as scoped:
                scoped.setattr(integrations, "CLOUD", replace(integrations.CLOUD, **{field: value}))
                assert (await approve(client, item)).status_code == 409
        calls.assert_not_called()
        item = await preview(client, "send", "brief.txt")
        assert (await approve(client, item)).status_code == 502
        assert (await approve(client, item)).status_code == 409
        calls.assert_called_once()
        events = (await client.get("/audit")).json()
        assert any(e["request_id"] == item["run"] and e["result"] == "uncertain" for e in events)
        assert "fixture-transport-only" not in str(events)


async def test_repeated_approval_processing(capsys):
    from statistics import median
    from time import perf_counter_ns
    from timeit import repeat

    from nanobot.permissions.policy import decide

    checks = repeat(lambda: decide(C.FILE_READ), number=10000, repeat=5)
    previews, confirmations = [], []
    app = create_app(rehearsal=True)
    async with client_for(app) as client:
        root = app.state.workspace
        for i in range(25):
            target = f"sample-{i}.txt"
            start = perf_counter_ns()
            item = await preview(client, "create", target, content="fixture")
            middle = perf_counter_ns()
            result = await approve(client, item)
            end = perf_counter_ns()
            assert result.is_success and (root / target).read_bytes() == b"fixture"
            previews.append((middle - start) / 1e6)
            confirmations.append((end - middle) / 1e6)
        assert not app.state.approvals and len(list(root.iterdir())) == 25
    assert not root.exists()
    with capsys.disabled():
        print(f"\nMedian read decision {median(checks) * 1e5:.0f} ns, "
              f"ASGI preview {median(previews):.2f} ms, create confirmation {median(confirmations):.2f} ms")


@pytest.mark.parametrize("name", ["HTTP", "CLI", "GATEWAY"])
async def test_parent_and_child_share_pinned_reads_and_audit(tmp_path, name):
    from nanobot.providers.base import LLMResponse, ToolCallRequest
    from nanobot.runtime import Profile, open_runtime

    note = tmp_path / "brief.txt"
    note.write_bytes(b"fixture observation")
    model = FixtureProvider()
    observation = LLMResponse(content=None, tool_calls=[ToolCallRequest("read", "read_file", {"path": note.name})])
    model.chat = AsyncMock(side_effect=[observation, LLMResponse(content="parent done"), observation,
                                       LLMResponse(content="child done")])
    audit = Audit()
    async with open_runtime(Profile[name], config=configuration(tmp_path), provider_factory=lambda _: model, audit=audit) as runtime:
        agent = runtime.agent
        assert await agent.process_direct("read brief") == "parent done"
        child = agent.subagents
        assert child.boundary is agent.boundary
        await child.spawn("read brief")
        async with asyncio.timeout(3):
            message = await agent.bus.consume_inbound()
        assert "child done" in message.content
        for call in model.chat.await_args_list:
            assert {d["function"]["name"] for d in call.kwargs["tools"]} == {"read_file"}
        for call in model.chat.await_args_list[1::2]:
            assert any(m.get("role") == "tool" and m["content"] == note.read_text() for m in call.kwargs["messages"])
        reads = [e for e in audit.snapshot() if e["capability"] == "file_read"]
        assert len(reads) == 2 and all(e["decision"] == "allow" for e in reads)
    assert list(tmp_path.iterdir()) == [note] and note.read_bytes() == b"fixture observation"


def test_unsupported_secret_service_preserves_disk(tmp_path, monkeypatch):
    from types import SimpleNamespace

    cfg = configuration(tmp_path)
    path = tmp_path / "settings.json"
    loader.save_config(cfg, path)
    before = path.read_bytes()
    cfg.providers.openai.api_key = "fixture-unsupported"
    monkeypatch.setattr(secrets, "os", SimpleNamespace(name="posix"))
    with pytest.raises(OSError, match="Windows user secret storage"):
        loader.save_config(cfg, path)
    assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


async def test_failed_rotation_preserves_key_and_redacts_surfaces(tmp_path, monkeypatch, caplog):
    from uuid import uuid4

    from loguru import logger

    original, replacement = uuid4().hex, uuid4().hex
    cfg = configuration(tmp_path)
    cfg.providers.openai.api_key = original
    path = tmp_path / "settings.json"
    loader.save_config(cfg, path)
    disk = path.read_bytes()
    messages = []
    sink = logger.add(lambda msg: messages.append(str(msg)))
    app = settings_app(path)
    try:
        async with client_for(app) as client:
            with monkeypatch.context() as fault:
                fault.setattr(loader.os, "replace", Mock(side_effect=OSError(replacement)))
                failed = await client.put("/config", json={"patch": {"providers": {"openai": {"apiKey": replacement}}}})
                assert failed.status_code == 503
            surfaces = [failed.text, (await client.get("/config")).text, (await client.get("/audit")).text,
                        (await client.get("/health")).text, caplog.text, *messages]
            assert all(s not in surface for s in (original, replacement) for surface in surfaces)
            files = [p for folder in (tmp_path, app.state.agent.workspace) for p in folder.rglob("*") if p.is_file()]
            assert all(s.encode() not in p.read_bytes() for p in files for s in (original, replacement))
    finally:
        logger.remove(sink)
    assert path.read_bytes() == disk and loader.load_config(path, strict=True).providers.openai.api_key == original
