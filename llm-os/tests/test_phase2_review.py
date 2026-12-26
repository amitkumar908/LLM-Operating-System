"""Independent Phase 2 regression cases for the running application."""

import asyncio
from pathlib import Path

import pytest
from phase2_support import FixtureProvider, client_for, configuration

import server
from nanobot.agent.loop import AgentLoop
from nanobot.agent.run import RunContext, bind_run, current_run
from nanobot.bus.events import InboundMessage
from nanobot.bus.queue import MessageBus
from nanobot.config.loader import load_config, save_config
from nanobot.providers.base import LLMResponse


async def test_failed_settings_save_remains_bootable(tmp_path):
    path = tmp_path / "config.json"
    config = configuration(tmp_path / "docs")
    save_config(config, path)
    initial = path.read_bytes()

    def build(cfg):
        if cfg.agents.defaults.model == "broken":
            raise ValueError("unconstructible selection")
        return FixtureProvider(cfg.agents.defaults.model)

    def application():
        return server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                                 config_writer=lambda cfg: save_config(cfg, path), provider_factory=build)

    async with client_for(application()) as client:
        rejected = await client.put("/config", json={"patch": {"agents": {"defaults": {"model": "broken"}}}})
        assert rejected.status_code == 422
        assert path.read_bytes() == initial
        assert (await client.post("/execute", json={"prompt": "after rejection"})).json()["response"] == "fixture"
    async with client_for(application()) as restarted:
        assert (await restarted.get("/health")).json()["agent_ready"]
        assert (await restarted.post("/execute", json={"prompt": "after restart"})).json()["response"] == "fixture"


async def test_settings_merge_concurrent_edits_and_masked_round_trip(tmp_path):
    config = configuration(tmp_path / "docs")
    config.agents.defaults.provider = "openai"
    config.providers.openai.api_key = "synthetic-existing-secret"
    path = tmp_path / "settings.json"
    save_config(config, path)
    built = []

    def build(cfg):
        built.append(FixtureProvider())
        return built[-1]

    app = server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                            config_writer=lambda cfg: save_config(cfg, path), provider_factory=build)
    async with client_for(app) as client:
        displayed = (await client.get("/config")).json()["providers"]["openai"]
        assert displayed == {"configured": True}
        masked = await client.put("/config", json={"patch": {"providers": {"openai": {"apiKey": "••••"}}}})
        assert masked.status_code == 422
        patches = [{"agents": {"defaults": {"temperature": 0.7}}},
                   {"providers": {"deepseek": {"apiKey": "synthetic-unused"}}}]
        results = await asyncio.gather(*(client.put("/config", json={"patch": patch}) for patch in patches))
        assert all(response.status_code == 200 for response in results)
        saved = load_config(path, strict=True)
        assert saved.providers.openai.api_key == config.providers.openai.api_key
        assert saved.agents.defaults.temperature == 0.7
        assert saved.providers.deepseek.api_key == "synthetic-unused"
        assert (await client.post("/config/reload")).status_code == 200
        assert len(built) == 1


async def test_scheduler_is_detached_and_rearming_preserves_inflight_job(tmp_path):
    from time import time

    from nanobot.cron.service import CronService
    from nanobot.cron.types import CronSchedule

    started, release, completed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    observed = []

    async def on_job(job):
        observed.append((job.name, current_run.get()))
        started.set()
        await release.wait()
        completed.set()

    service = CronService(tmp_path / "jobs.json", on_job)
    await service.start()
    try:
        origin = RunContext.from_message(InboundMessage("cli", "user", "first", "schedule"), tmp_path, None)
        with bind_run(origin):
            service.add_job("first", CronSchedule(kind="at", at_ms=int(time() * 1000) + 50), "first")
        await asyncio.wait_for(started.wait(), 3)
        service.add_job("later", CronSchedule(kind="every", every_ms=60000), "later")
        release.set()
        await asyncio.wait_for(completed.wait(), 3)
        assert observed == [("first", None)]
    finally:
        await service.aclose()


@pytest.mark.parametrize("outcome", ["raise", "cancel"])
async def test_direct_turn_restores_outer_context_after_failure(tmp_path, outcome):
    from nanobot.providers.errors import Failure, InferenceError

    entered, seen = asyncio.Event(), []

    class Interrupted(FixtureProvider):
        async def chat(self, messages, **kwargs):
            seen.append(current_run.get())
            if len(seen) == 1:
                entered.set()
                if outcome == "cancel":
                    await asyncio.Event().wait()
                raise ValueError("fixture provider failure")
            return LLMResponse(content=current_run.get().chat_id)

    agent = AgentLoop(MessageBus(), Interrupted(), tmp_path)
    outer = RunContext.from_message(InboundMessage("cli", "u", "outer", "outer"), tmp_path, None)

    async def turns():
        tool = agent.tools.get("message")
        with bind_run(outer):
            tool._sent_in_turn = True
            with pytest.raises(asyncio.CancelledError if outcome == "cancel" else InferenceError) as failure:
                await agent.process_direct("first", "session-a", chat_id="a")
            if outcome == "raise":
                assert failure.value.code == Failure.INVALID_RESPONSE
            assert current_run.get() is outer and tool._sent_in_turn
            assert await agent.process_direct("second", "session-b", chat_id="b") == "b"
            assert current_run.get() is outer
        assert current_run.get() is None

    task = asyncio.create_task(turns())
    await asyncio.wait_for(entered.wait(), 3)
    if outcome == "cancel":
        task.cancel()
    await asyncio.wait_for(task, 3)
    assert [(ctx.chat_id, ctx.conversation_id) for ctx in seen] == [("a", "session-a"), ("b", "session-b")]


async def test_same_runtime_overlapping_requests_ignore_unrelated_replies(tmp_path):
    from nanobot.bus.events import OutboundMessage

    entered, release = asyncio.Event(), asyncio.Event()
    seen = []

    class Paused(FixtureProvider):
        async def chat(self, messages, **kwargs):
            run = current_run.get()
            seen.append(run)
            entered.set()
            await release.wait()
            return LLMResponse(content=run.conversation_id)

    app = server.create_app(local_provider=Paused(), workspace=tmp_path)
    async with client_for(app) as client:
        async def submit(user):
            response = await client.post("/execute", json={"prompt": "reply", "user_id": user})
            assert response.status_code == 200
            return response.json()

        async with asyncio.timeout(5), asyncio.TaskGroup() as group:
            first = group.create_task(submit("first"))
            await entered.wait()
            second = group.create_task(submit("second"))
            while len(app.state.pending) != 2:
                await asyncio.sleep(0)
            await app.state.agent.bus.publish_outbound(
                OutboundMessage("other", seen[0].chat_id, "wrong channel", request_id=seen[0].request_id))
            await app.state.agent.bus.publish_outbound(
                OutboundMessage("api", seen[0].chat_id, "wrong origin", request_id="unrelated"))
            release.set()
        for task, run in zip((first, second), seen, strict=True):
            data = task.result()
            assert (data["response"], data["session_key"]) == (f"api:{data['user_id']}", run.chat_id)
        assert [run.conversation_id for run in seen] == ["api:first", "api:second"]
        assert not app.state.pending


async def test_failed_consumer_drains_active_turn_and_rejects_reload(tmp_path):
    entered, exited = asyncio.Event(), asyncio.Event()

    class Slow(FixtureProvider):
        async def chat(self, messages, **kwargs):
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                exited.set()

    provider = Slow()
    app = server.create_app(configured=True, config_reader=lambda: configuration(tmp_path),
                            provider_factory=lambda _: provider)
    async with client_for(app) as client:
        async with asyncio.timeout(5):
            request = asyncio.create_task(client.post("/execute", json={"prompt": "hold"}))
            await entered.wait()
            # A transport exception makes the actual reply consumer exit.
            await app.state.agent.bus.outbound.put(None)
            assert (await request).status_code == 503
            assert (await client.get("/health")).json()["status"] == "error"
            assert (await client.post("/config/reload")).status_code == 503
            await exited.wait()
            assert not app.state.pending
    assert provider.closed == 1


async def test_http_timeout_releases_waiter_and_shutdown_joins_work(tmp_path, monkeypatch):
    entered, exited = asyncio.Event(), asyncio.Event()

    class Slow(FixtureProvider):
        async def chat(self, messages, **kwargs):
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                exited.set()

    provider = Slow()
    app = server.create_app(configured=True, config_reader=lambda: configuration(tmp_path),
                            provider_factory=lambda _: provider)
    monkeypatch.setattr("nanobot.api.execution.REQUEST_TIMEOUT_SECONDS", 0.2)
    async with asyncio.timeout(5):
        async with client_for(app) as client:
            request = asyncio.create_task(client.post("/execute", json={"prompt": "hold"}))
            await entered.wait()
            assert (await request).status_code == 504
            assert not app.state.pending
        assert exited.is_set() and provider.closed == 1


def test_cli_refresh_preserves_unrecognized_settings(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from nanobot.cli.commands import app

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    path = tmp_path / ".nanobot" / "config.json"
    path.parent.mkdir()
    before = b'{"futureOption":true,"providers":{"openai":{"apiKey":"fixture"}}}'
    path.write_bytes(before)
    result = CliRunner().invoke(app, ["onboard"], input="n\n")
    assert result.exit_code != 0
    assert path.read_bytes() == before


async def test_configured_operator_routes_without_connector(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    app = server.create_app(configured=True, config_reader=lambda: configuration(tmp_path / "workspace"),
                            provider_factory=lambda _: FixtureProvider())
    async with client_for(app) as client:
        assert (await client.get("/auth/google/status")).json()["connected"] is False
        assert (await client.post("/auth/google/start", json={"email": "test@example.invalid"})).status_code == 501
        assert (await client.post("/auth/google/start", json={})).status_code == 422
        assert (await client.post("/execute", json={"prompt": ""})).status_code == 422
        assert (await client.post("/execute", json={"prompt": "/stop"})).json()["response"] == "No active task to stop."


@pytest.mark.parametrize("external_edit", [True, False])
async def test_settings_validation_interleaves_with_another_writer(tmp_path, external_edit):
    entered, release = asyncio.Event(), asyncio.Event()
    path = tmp_path / "settings.json"
    original = configuration(tmp_path / "docs")
    save_config(original, path)

    class Candidate(FixtureProvider):
        async def aclose(self):
            entered.set()
            await release.wait()
            await super().aclose()

    def build(cfg):
        if cfg.agents.defaults.model == "new":
            return Candidate()
        return FixtureProvider()

    app = server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                            config_writer=lambda cfg: save_config(cfg, path), provider_factory=build)
    async with client_for(app) as client, asyncio.timeout(5):
        async def patch(**fields):
            return await client.put("/config", json={"patch": {"agents": {"defaults": fields}}})

        first = asyncio.create_task(patch(model="new"))
        await entered.wait()
        if external_edit:
            original.agents.defaults.temperature = 0.8
            save_config(original, path)
            external_bytes = path.read_bytes()
            release.set()
            assert (await first).status_code == 409 and path.read_bytes() == external_bytes
        else:
            second = asyncio.create_task(patch(temperature=0.8))
            await asyncio.sleep(0)
            release.set()
            assert all(item.status_code == 200 for item in await asyncio.gather(first, second))
            saved = load_config(path, strict=True)
            assert saved.agents.defaults.model == "new" and saved.agents.defaults.temperature == 0.8


async def test_invalid_workspace_change_leaves_boot_file_intact(tmp_path):
    path = tmp_path / "settings.json"
    config = configuration(tmp_path / "docs")
    save_config(config, path)
    initial = path.read_bytes()
    app = server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                            config_writer=lambda cfg: save_config(cfg, path), provider_factory=lambda _: FixtureProvider())
    async with client_for(app) as client:
        impossible = str(path / "subdirectory")
        result = await client.put("/config", json={"patch": {"agents": {"defaults": {"workspace": impossible}}}})
        assert result.status_code == 422 and path.read_bytes() == initial


async def test_saved_provider_fails_later_and_can_be_repaired_after_restart(tmp_path):
    path = tmp_path / "settings.json"
    save_config(configuration(tmp_path / "docs"), path)
    unavailable = False

    def build(cfg):
        if unavailable and cfg.agents.defaults.model == "next":
            raise RuntimeError("fixture dependency no longer available")
        return FixtureProvider(cfg.agents.defaults.model)

    def application():
        return server.create_app(configured=True, config_reader=lambda: load_config(path, strict=True),
                                 config_writer=lambda cfg: save_config(cfg, path), provider_factory=build)

    async with client_for(application()) as client:
        selection = {"patch": {"agents": {"defaults": {"model": "next"}}}}
        assert (await client.put("/config", json=selection)).status_code == 200
        saved = path.read_bytes()
        unavailable = True
        assert (await client.post("/config/reload")).status_code == 422
        assert (await client.post("/execute", json={"prompt": "old binding"})).json()["response"] == "fixture"
        assert path.read_bytes() == saved
    async with client_for(application()) as restarted:
        health = (await restarted.get("/health")).json()
        assert health["status"] == "error" and not health["agent_ready"] and not health["bus_routing"]
        assert (await restarted.post("/execute", json={"prompt": "offline"})).status_code == 503
        assert (await restarted.get("/config")).json()["agents"]["defaults"]["model"] == "next"
        assert path.read_bytes() == saved
        repair = {"patch": {"agents": {"defaults": {"model": "fixture"}}}}
        assert (await restarted.put("/config", json=repair)).status_code == 200
        assert (await restarted.post("/config/reload")).json()["status"] == "reloaded"
        assert (await restarted.get("/health")).json()["status"] == "ok"
        assert (await restarted.post("/execute", json={"prompt": "recovered"})).json()["response"] == "fixture"


def test_interactive_cli_only_displays_its_own_destination(tmp_path, monkeypatch):
    import signal
    from unittest.mock import AsyncMock

    from typer.testing import CliRunner

    from nanobot.cli import commands
    from nanobot.providers.base import ToolCallRequest

    class Messenger(FixtureProvider):
        async def chat(self, messages, **kwargs):
            if messages[-1]["role"] == "tool":
                return LLMResponse(content="correct CLI response")
            return LLMResponse(content=None, tool_calls=[ToolCallRequest(
                "send", "message", {"content": "different recipient's message", "channel": "other", "chat_id": "room"},
            )])

    config = configuration(tmp_path / "docs")
    provider = Messenger()
    monkeypatch.setattr("nanobot.config.loader.load_config", lambda **kwargs: config)
    monkeypatch.setattr("nanobot.runtime.make_provider", lambda _: provider)
    monkeypatch.setattr(commands, "_init_prompt_session", lambda: None)
    monkeypatch.setattr(commands, "_read_interactive_input_async", AsyncMock(side_effect=["send", "exit"]))
    previous = signal.getsignal(signal.SIGINT)
    result = CliRunner().invoke(commands.app, ["agent", "--session", "cli:room", "--no-markdown"])
    assert result.exit_code == 0, repr(result.exception)
    assert "different recipient's message" not in result.output
    assert "workspace policy" in result.output and "correct CLI response" not in result.output
    assert provider.closed == 1 and signal.getsignal(signal.SIGINT) == previous
