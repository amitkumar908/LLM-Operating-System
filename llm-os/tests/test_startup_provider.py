"""Configured startup failures and concurrent first activation use disposable bindings."""

import asyncio
import builtins

import pytest
from phase2_support import FixtureProvider, client_for, configuration

from nanobot.runtime import make_provider
from nanobot.server import create_app


@pytest.mark.parametrize("missing", ["openai", "openai._client"])
async def test_selected_adapter_import_failure_leaves_settings_repairable(
    tmp_path, monkeypatch, missing
):
    docs = tmp_path / "documents"
    docs.mkdir()
    config = configuration(docs)
    config.agents.defaults.provider = "custom"
    original_import = builtins.__import__

    def incomplete(name, *args, **kwargs):
        if name == "nanobot.providers.custom_provider":
            raise ModuleNotFoundError("Synthetic adapter import failure", name=missing)
        return original_import(name, *args, **kwargs)

    app = create_app(
        configured=True,
        config_reader=lambda: config,
        provider_factory=make_provider,
        history_directory=tmp_path / "history",
    )
    with monkeypatch.context() as controlled:
        controlled.setattr(builtins, "__import__", incomplete)
        async with client_for(app) as client:
            health = (await client.get("/health")).json()
            assert health["status"] == "error"
            assert not health["agent_ready"] and not health["bus_routing"]
            assert (await client.get("/config")).status_code == 200
            assert (await client.post("/config/reload")).status_code == 422
            assert app.state.runtime is None
    assert app.state.history.lease is None


async def test_concurrent_first_reload_binds_once_and_releases_on_restart(tmp_path):
    docs = tmp_path / "documents"
    docs.mkdir()
    config = configuration(docs)
    providers = []

    def construct(settings):
        if settings.agents.defaults.provider != "custom":
            return make_provider(settings)
        provider = FixtureProvider()
        providers.append(provider)
        return provider

    app = create_app(
        configured=True,
        config_reader=lambda: config,
        provider_factory=construct,
        history_directory=tmp_path / "history",
    )
    async with client_for(app) as client:
        assert app.state.runtime is None
        config.agents.defaults.provider = "custom"
        replies = await asyncio.gather(*(client.post("/config/reload") for _ in range(4)))
        assert all(reply.status_code == 200 for reply in replies)
        assert len(providers) == 1 and app.state.runtime.binding.provider is providers[0]
        assert set(app.state.runtime.tasks) == {"outbound-dispatcher", "agent-run"}
    assert providers[0].closed == 1
    async with client_for(app) as client:
        assert (await client.get("/health")).json()["agent_ready"] and len(providers) == 2
    assert [provider.closed for provider in providers] == [1, 1] and app.state.history.lease is None


async def test_cancel_startup_after_provider_acquisition_unwinds_before_serving(
    tmp_path, monkeypatch
):
    from nanobot.api import lifecycle

    docs = tmp_path / "documents"
    docs.mkdir()
    provider = FixtureProvider()
    app = create_app(
        configured=True,
        config_reader=lambda: configuration(docs),
        provider_factory=lambda _: provider,
        history_directory=tmp_path / "history",
    )
    acquired = asyncio.Event()
    activate = lifecycle.activate

    async def held(*args, **kwargs):
        await activate(*args, **kwargs)
        acquired.set()
        await asyncio.Event().wait()

    async def start():
        async with app.router.lifespan_context(app):
            pytest.fail("Serving began before startup finished")

    monkeypatch.setattr(lifecycle, "activate", held)
    startup = asyncio.create_task(start())
    try:
        await asyncio.wait_for(acquired.wait(), timeout=5)
        tasks = list(app.state.runtime.tasks.values())
    finally:
        startup.cancel()
        with pytest.raises(asyncio.CancelledError):
            await startup
    assert provider.closed == 1 and all(task.done() for task in tasks)
    assert app.state.runtime is None and app.state.resources is None
