"""Runtime selection, ownership, isolation and configured HTTP contracts."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from phase2_support import FixtureProvider, client_for, configuration

import server
from nanobot.agent.loop import AgentLoop
from nanobot.agent.run import RunContext, bind_run, current_run
from nanobot.agent.tools.cron import CronTool
from nanobot.agent.tools.message import MessageTool
from nanobot.agent.tools.spawn import SpawnTool
from nanobot.bus.events import InboundMessage
from nanobot.bus.queue import MessageBus
from nanobot.config.loader import load_config, save_config
from nanobot.config.schema import Config, MCPServerConfig
from nanobot.providers.base import LLMResponse, ToolCallRequest
from nanobot.providers.custom_provider import CustomProvider
from nanobot.runtime import Profile, ProviderNotConfiguredError, make_provider, open_runtime


@pytest.mark.parametrize("profile", [Profile.HTTP, Profile.CLI, Profile.GATEWAY])
async def test_configured_profiles_share_construction(tmp_path, profile, monkeypatch):
    config = configuration(tmp_path)
    provider = FixtureProvider()
    connector = AsyncMock()
    async with open_runtime(profile, config=config, provider_factory=lambda _: provider, connector=connector) as runtime:
        assert set(runtime.agent.tools.tool_names) == {"read_file", "list_dir"}
        assert runtime.agent.document_root == tmp_path
        assert runtime.agent.workspace != tmp_path
        assert runtime.agent.provider is runtime.agent.subagents.provider is provider
        assert runtime.agent.model == runtime.agent.subagents.model == "fixture"
        connector.assert_not_called()
    assert provider.closed == 1


@pytest.mark.parametrize("selection", ["openai-codex", "openai_codex", "auto", "custom"])
async def test_provider_aliases(selection):
    config = Config()
    config.agents.defaults.model = "openai-codex/fixture"
    config.agents.defaults.provider = selection
    if selection != "custom":
        with pytest.raises(ProviderNotConfiguredError):
            make_provider(config)
        return
    provider = make_provider(config)
    assert isinstance(provider, CustomProvider)
    await provider.aclose()


async def test_failed_start_unwinds_resources_then_same_app_restarts(tmp_path, monkeypatch):
    config = configuration(tmp_path)
    config.tools.mcp_servers = {"fixture": MCPServerConfig()}
    constructed = []
    def build(_):
        provider = FixtureProvider()
        constructed.append(provider)
        return provider
    original = AgentLoop.__init__
    def initialize(self, *args, **kwargs):
        if len(constructed) == 1:
            raise RuntimeError("fixture startup failed")
        original(self, *args, **kwargs)
    monkeypatch.setattr(AgentLoop, "__init__", initialize)
    app = server.create_app(configured=True, config_reader=lambda: config, provider_factory=build)
    with pytest.raises(RuntimeError, match="fixture startup failed"):
        async with client_for(app):
            pytest.fail("Startup should have failed")
    assert constructed[0].closed == 1 and app.state.runtime is None

    for attempt in (2, 3):
        async with client_for(app) as client:
            active = app.state.runtime
            tasks = list(active.tasks.values())
            assert len(tasks) == 2 and (await client.get("/health")).json()["agent_ready"]
            with pytest.raises(RuntimeError, match="already running"):
                async with app.router.lifespan_context(app):
                    pytest.fail("Duplicate lifespan")
            with pytest.raises(RuntimeError):
                active.start_task("agent-run", asyncio.sleep(0))
        await active.stop_tasks()
        assert all(task.done() for task in tasks)
        assert constructed[-1].closed == 1
    assert len(constructed) == 3


async def test_lost_consumer_changes_health_and_execution(tmp_path):
    app = server.create_app(workspace=tmp_path, local_provider=FixtureProvider())
    async with client_for(app) as client:
        consumer = app.state.runtime.tasks["outbound-dispatcher"]
        consumer.cancel()
        # A started dispatcher treats cancellation as normal shutdown. An unstarted
        # task raises CancelledError before it enters the coroutine body.
        try:
            await consumer
        except asyncio.CancelledError:
            pass
        health = (await client.get("/health")).json()
        assert health["status"] == "error" and not health["bus_routing"] and not health["agent_ready"]
        assert (await client.post("/execute", json={"prompt": "hello"})).status_code == 503


async def test_two_interleaved_http_runs_read_their_own_documents(tmp_path):
    barrier = asyncio.Barrier(2)
    seen = []

    class Reader(FixtureProvider):
        async def chat(self, messages, **kwargs):
            run = current_run.get()
            assert run is not None
            if messages[-1]["role"] == "tool":
                return LLMResponse(content=messages[-1]["content"])
            seen.append(run)
            await asyncio.wait_for(barrier.wait(), 3)
            return LLMResponse(content=None, tool_calls=[ToolCallRequest("read", "read_file", {"path": "note.txt"})])

    async def read(label):
        directory = tmp_path / label
        directory.mkdir()
        (directory / "note.txt").write_text(label, encoding="utf-8")
        provider = Reader()
        app = server.create_app(workspace=directory, local_provider=provider)
        async with client_for(app) as client:
            result = await client.post("/execute", json={"user_id": label, "prompt": "read note.txt"})
            assert result.status_code == 200
            data = result.json()
            assert data["response"] == data["user_id"] == label
            return data["session_key"]
    keys = await asyncio.gather(read("first"), read("second"))
    assert {r.chat_id for r in seen} == set(keys)
    assert {(r.workspace.name, r.conversation_id) for r in seen} == {("first", "api:first"), ("second", "api:second")}
    assert len({r.run_id for r in seen}) == len({r.request_id for r in seen}) == 2
    assert current_run.get() is None


async def test_shared_destination_tools_use_task_local_context(tmp_path):
    barrier = asyncio.Barrier(2)
    sent = []
    async def capture(msg):
        await asyncio.wait_for(barrier.wait(), 3)
        sent.append((msg.chat_id, msg.content, msg.metadata["message_id"], msg.metadata["slack"]["thread_ts"]))
    message = MessageTool(send_callback=capture)
    other_destination = AsyncMock()
    forward = MessageTool(send_callback=other_destination)
    manager = Mock()
    manager.spawn = AsyncMock(return_value="fixture")
    spawn = SpawnTool(manager)
    cron_service = Mock()
    cron = CronTool(cron_service)

    async def run(label):
        msg = InboundMessage("slack", "fixture", label, "note",
                             metadata={"message_id": label, "slack": {"thread_ts": label}})
        context = RunContext.from_message(msg, tmp_path / label, "session-" + label)
        msg.metadata["slack"]["thread_ts"] = "changed after submission"
        with bind_run(context):
            await message._execute(label)
            assert message._sent_in_turn
            await forward._execute(label, chat_id="another room")
            await spawn._execute(label)
            await cron._execute(action="add", message=label, every_seconds=60)
        assert current_run.get() is None
    await asyncio.gather(run("first"), run("second"))
    assert set(sent) == {(key, key, key, key) for key in ("first", "second")}
    assert len(other_destination.await_args_list) == 2
    assert all(call.args[0].metadata == {"message_id": None} for call in other_destination.await_args_list)
    assert {(c.kwargs["task"], c.kwargs["origin_chat_id"], c.kwargs["session_key"]) for c in manager.spawn.await_args_list} == {
        ("first", "first", "session-first"), ("second", "second", "session-second"),
    }
    assert {(c.kwargs["to"], c.kwargs["message"]) for c in cron_service.add_job.call_args_list} == {
        ("first", "first"), ("second", "second"),
    }


async def test_settings_validate_build_swap_and_restart(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    config = configuration(tmp_path / "docs")
    save_config(config, path)
    built = []
    def factory(cfg):
        if cfg.agents.defaults.model == "broken":
            raise RuntimeError("fixture rejected candidate")
        built.append(FixtureProvider(cfg.agents.defaults.model))
        return built[-1]
    app = server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                            config_writer=lambda cfg: save_config(cfg, path), provider_factory=factory)
    async with client_for(app) as client:
        agent = app.state.agent
        initial = path.read_bytes()
        invalid = await client.put("/config", json={"patch": {"agents": {"defaults": {"maxTokens": 0}}}})
        assert invalid.status_code == 422 and path.read_bytes() == initial
        with monkeypatch.context() as scoped:
            scoped.setattr("nanobot.config.loader.os.replace", Mock(side_effect=OSError("fixture write failure")))
            unsaved = await client.put("/config", json={"patch": {"agents": {"defaults": {"temperature": 0.3}}}})
            assert unsaved.status_code == 503 and path.read_bytes() == initial
        original = built[0]
        async def patch_defaults(**fields):
            result = await client.put("/config", json={"patch": {"agents": {"defaults": fields}}})
            assert result.status_code == 200
        # An operator can still edit the file directly, bypassing PUT validation.
        config.agents.defaults.model = "broken"
        config.agents.defaults.temperature = 0.45
        config.agents.defaults.max_tool_iterations = 5
        save_config(config, path)
        external_update = path.read_bytes()
        failed = await client.post("/config/reload")
        assert failed.status_code == 422 and agent.temperature == 0.1 and agent.max_iterations == 40
        assert path.read_bytes() == external_update
        assert original.closed == 0 and agent.provider is agent.subagents.provider is original
        answer = await client.post("/execute", json={"prompt": "say hello"})
        assert answer.json()["response"] == "fixture"
        await patch_defaults(model="next", maxTokens=222, memoryWindow=21, reasoningEffort="low", provider="custom")
        assert (await client.post("/config/reload")).json()["status"] == "reloaded"
        assert original.closed == 1 and agent.provider is agent.subagents.provider is built[-1]
        replacement = agent.provider
        assert agent.model == "next" and agent.max_iterations == 5 and agent.subagents.temperature == 0.45
        assert agent.max_tokens == agent.subagents.max_tokens == 222
        assert agent.reasoning_effort == agent.subagents.reasoning_effort == "low"
        assert agent.memory_window == 21 and app.state.runtime.config.agents.defaults.provider == "custom"
        assert (await client.post("/config/reload")).json()["changes"] == ["no changes detected"]
        rotated = await client.put("/config", json={"patch": {"providers": {"custom": {"apiKey": "fixture-key"}}}})
        assert rotated.status_code == 200
        assert (await client.post("/config/reload")).json()["status"] == "reloaded"
        assert agent.provider is agent.subagents.provider is built[-1] and replacement.closed == 1
        await patch_defaults(workspace=str(tmp_path / "new"), temperature=1)
        result = (await client.post("/config/reload")).json()
        assert result["status"] == "restart_required" and "agents.defaults.workspace" in result["restart_required"]
        assert agent.temperature == 0.45
        path.write_text("invalid JSON", encoding="utf-8")
        assert (await client.post("/config/reload")).status_code == 422 and built[-1].closed == 0
    assert [p.closed for p in built] == [1, 1, 1, 1, 1]


async def test_busy_reload_preserves_running_request(tmp_path):
    started, finish = asyncio.Event(), asyncio.Event()
    class Slow(FixtureProvider):
        async def chat(self, messages, **kwargs):
            started.set()
            await finish.wait()
            return LLMResponse(content=self.model)
    config = configuration(tmp_path)
    provider = Slow()
    app = server.create_app(configured=True, config_reader=lambda: config, provider_factory=lambda _: provider)
    async with client_for(app) as client:
        request = asyncio.create_task(client.post("/execute", json={"prompt": "wait"}))
        try:
            await asyncio.wait_for(started.wait(), 2)
            config.agents.defaults.temperature = 0.7
            assert (await client.post("/config/reload")).status_code == 409
            assert app.state.agent.temperature == 0.1 and provider.closed == 0
        finally:
            finish.set()
        assert (await request).json()["response"] == "fixture"
        assert (await client.post("/config/reload")).status_code == 200
        assert app.state.agent.temperature == 0.7
    assert provider.closed == 1


async def test_missing_provider_recovery_does_not_start_duplicate_consumers(tmp_path):
    from nanobot.runtime import ProviderNotConfiguredError

    config = configuration(tmp_path)
    def build(cfg):
        if cfg.agents.defaults.model == "fixture":
            raise ProviderNotConfiguredError("missing")
        return FixtureProvider(cfg.agents.defaults.model)
    app = server.create_app(configured=True, config_reader=lambda: config, provider_factory=build)
    async with client_for(app) as client:
        assert not (await client.get("/health")).json()["agent_ready"]
        config.agents.defaults.model = "available"
        assert (await client.post("/config/reload")).json()["status"] == "reloaded"
        tasks = dict(app.state.runtime.tasks)
        assert (await client.post("/config/reload")).json()["changes"] == ["no changes detected"]
        assert app.state.runtime.tasks == tasks
        assert (await client.post("/execute", json={"prompt": "hello"})).json()["response"] == "available"


def test_atomic_save_preserves_existing_file_after_replace_failure(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    cfg = configuration(tmp_path)
    save_config(cfg, path)
    previous = path.read_bytes()
    monkeypatch.setattr("nanobot.config.loader.os.replace", Mock(side_effect=OSError("fixture write failure")))
    cfg.agents.defaults.model = "replacement"
    with pytest.raises(OSError):
        save_config(cfg, path)
    assert path.read_bytes() == previous and list(tmp_path.iterdir()) == [path]


async def test_subagent_inherits_correct_session_and_workspace(tmp_path):
    from nanobot.agent.subagent import SubagentManager

    barrier = asyncio.Barrier(2)
    class Child(FixtureProvider):
        async def chat(self, messages, **kwargs):
            if messages[-1]["role"] == "tool":
                return LLMResponse(content=messages[-1]["content"])
            await asyncio.wait_for(barrier.wait(), 3)
            return LLMResponse(content=None, tool_calls=[ToolCallRequest("read", "read_file", {"path": "note.txt"})])

    async def run(label):
        root = tmp_path / label
        root.mkdir()
        (root / "note.txt").write_text("observation-" + label, encoding="utf-8")
        bus = MessageBus()
        manager = SubagentManager(Child(), root, bus, restrict_to_workspace=True)
        request = InboundMessage("cli", label, label, "read", conversation_id="conversation-" + label,
                                 metadata={"message_id": "thread-" + label, "group_id": "group-" + label})
        ctx = RunContext.from_message(request, root, "session-" + label)
        with bind_run(ctx):
            assert "denied" in await SpawnTool(manager).execute("Read note.txt")
            await SpawnTool(manager)._execute("Read note.txt")  # Isolated child routing contract.
        msg = await asyncio.wait_for(bus.consume_inbound(), 3)
        assert msg.chat_id == "cli:" + label and msg.session_key == ctx.session_key
        assert msg.request_id == ctx.request_id and msg.conversation_id == ctx.conversation_id
        assert msg.metadata.get("message_id") == ctx.message_id
        assert msg.metadata.get("group_id") == "group-" + label
        assert "observation-" + label in msg.content
        await manager.cancel_all()
        return msg.content
    first, second = await asyncio.gather(run("first"), run("second"))
    assert "observation-second" not in first and "observation-first" not in second


def test_cli_one_shot_uses_shared_provider_and_closes_it(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from nanobot.cli.commands import app

    config = configuration(tmp_path / "cli")
    provider = FixtureProvider("answer-from-cli")
    monkeypatch.setattr("nanobot.config.loader.load_config", lambda *a, **kw: config)
    monkeypatch.setattr("nanobot.runtime.make_provider", lambda cfg: provider)
    result = CliRunner().invoke(app, ["agent", "-m", "/help", "--no-markdown"])
    assert result.exit_code == 0, repr(result.exception)
    assert "/stop" in result.output and provider.closed == 1


async def test_gateway_partial_service_start_cleans_up(tmp_path, monkeypatch):
    from nanobot.cli.commands import _serve_gateway
    from nanobot.heartbeat.service import HeartbeatService

    provider = FixtureProvider()
    async with open_runtime(Profile.GATEWAY, config=configuration(tmp_path), provider_factory=lambda _: provider) as rt:
        monkeypatch.setattr(HeartbeatService, "start", AsyncMock(side_effect=RuntimeError("startup failed")))
        finish_heartbeat = AsyncMock()
        monkeypatch.setattr(HeartbeatService, "aclose", finish_heartbeat)
        with pytest.raises(RuntimeError, match="startup failed"):
            await _serve_gateway(rt)
        assert not rt.agent.cron_service._running and not rt.tasks
        finish_heartbeat.assert_awaited_once()
    assert provider.closed == 1


def test_litellm_provider_construction_keeps_credentials_instance_local(monkeypatch):
    import os

    import litellm

    monkeypatch.setenv("OPENAI_API_KEY", "unchanged-fixture")
    original = litellm.api_base
    cfg = configuration(Path("unused"))
    cfg.agents.defaults.provider = "openai"
    cfg.providers.openai.api_base = "http://127.0.0.1:1/v1"
    cfg.providers.openai.api_key = "fixture-only"
    from nanobot.providers.litellm_provider import LiteLLMProvider
    configured = LiteLLMProvider(api_key=cfg.providers.openai.api_key, api_base=cfg.providers.openai.api_base,
                                 default_model="fixture", provider_name="openai")
    assert configured.api_base == cfg.providers.openai.api_base and configured.api_key == "fixture-only"
    assert os.environ["OPENAI_API_KEY"] == "unchanged-fixture" and litellm.api_base == original


async def test_approved_connector_cancellation_requires_fresh_consent_on_retry_and_restart(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()
    opened, closed = [], []

    async def connect(config, registry, resources):
        number = len(opened) + 1
        opened.append(number)
        resources.callback(closed.append, number)
        entered.set()
        await release.wait()
        return {"local_status": "connected"}

    app = server.create_app(workspace=tmp_path, local_provider=FixtureProvider(), connector=connect)
    async def preview(client):
        value = (await client.post("/actions", json={"operation": "enable", "target": "local-status"})).json()
        return client.post(f"/actions/{value['run']}/approve", json={"approval": value["approval"]})

    async with client_for(app) as client:
        assert not opened
        first = asyncio.create_task(await preview(client))
        await asyncio.wait_for(entered.wait(), 2)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        assert closed == [1] and not app.state.enabled
        release.set()
        approvals = [await preview(client), await preview(client)]
        results = await asyncio.gather(*approvals)
        assert sorted(r.status_code for r in results) == [200, 409]
    async with client_for(app) as client:
        assert not app.state.enabled
        assert (await (await preview(client))).is_success
    assert opened == closed == [1, 2, 3]


async def test_gateway_one_shot_job_runs_once_and_delivers_to_its_destination(tmp_path, monkeypatch):
    from time import time

    from nanobot.channels.manager import ChannelManager
    from nanobot.cli.commands import _serve_gateway
    from nanobot.cron.types import CronSchedule

    config = configuration(tmp_path)
    config.gateway.heartbeat.enabled = False
    provider = FixtureProvider("scheduled fixture reply")
    provider.chat = AsyncMock(wraps=provider.chat)
    ready = asyncio.Event()

    async def offline_channels(manager):
        ready.set()

    monkeypatch.setattr(ChannelManager, "start_all", offline_channels)
    async with open_runtime(Profile.GATEWAY, config=config, provider_factory=lambda _: provider) as runtime:
        gateway = asyncio.create_task(_serve_gateway(runtime))
        try:
            await asyncio.wait_for(ready.wait(), timeout=3)
            cron = runtime.agent.cron_service
            schedule = CronSchedule(kind="at", at_ms=int(time() * 1000) + 100)
            job = cron.add_job("fixture", schedule, "return the fixture reply",
                               deliver=True, channel="fixture", to="fixture-recipient")
            async with asyncio.timeout(3):
                while job.enabled:
                    await asyncio.sleep(0.01)
            assert job.state.last_status == "error" and cron.list_jobs() == []
            provider.chat.assert_not_awaited()
            assert runtime.agent.bus.outbound_size == 0
            local_job = cron.add_job("local", CronSchedule(kind="at", at_ms=int(time() * 1000) + 50), "local")
            async with asyncio.timeout(3):
                while local_job.enabled:
                    await asyncio.sleep(0.01)
            assert local_job.state.last_status == "ok" and runtime.agent.bus.outbound_size == 0
            provider.chat.assert_awaited_once()
        finally:
            gateway.cancel()
            with pytest.raises(asyncio.CancelledError):
                await gateway
    assert provider.closed == 1
