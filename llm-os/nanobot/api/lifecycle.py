"""Own the HTTP runtime from startup through its last pending response."""

import asyncio
import os
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, HTTPException
from loguru import logger

from nanobot.api.execution import dispatch_outbound
from nanobot.config.schema import Config
from nanobot.runtime import (
    Profile,
    ProviderInitializationError,
    ProviderNotConfiguredError,
    open_runtime,
)


async def activate(app: FastAPI, profile: Profile, **kwargs) -> None:
    """Publish the HTTP runtime after both consumers have started."""
    state = app.state
    async with AsyncExitStack() as candidate:
        runtime = await candidate.enter_async_context(open_runtime(profile, **kwargs))

        def consumer_done(task: asyncio.Task) -> None:
            if state.runtime is runtime and not runtime.routing_ready:
                if not task.cancelled() and (error := task.exception()) is not None:
                    logger.error("Routing consumer {} failed ({})", task.get_name(), type(error).__name__)
                runtime.request_stop()
                for future in tuple(state.pending.values()):
                    if not future.done():
                        future.set_exception(HTTPException(503, "Runtime stopped"))

        worker = runtime.start_task("agent-run", runtime.agent.run())
        dispatcher = runtime.start_task("outbound-dispatcher", dispatch_outbound(runtime.agent.bus, state.pending))
        worker.add_done_callback(consumer_done)
        dispatcher.add_done_callback(consumer_done)
        state.resources.push_async_callback(candidate.pop_all().aclose)
        state.runtime = runtime
        state.provider_failed = False
        state.agent = runtime.agent
        state.connectors = runtime.connectors


def local_workspace(selected: str | Path | None, scratch: Path) -> Path:
    if selected:
        directory = Path(selected)
        if os.name == "nt" and directory.drive.startswith(chr(92)):
            raise ValueError("LLM_OS_WORKSPACE must be a local directory")
        directory = directory.resolve(strict=True)
        if not directory.is_dir():
            raise ValueError("LLM_OS_WORKSPACE must be an existing directory")
        return directory
    directory = scratch / "workspace"
    directory.mkdir()
    return directory


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = app.state
    if getattr(state, "resources", None) is not None:
        raise RuntimeError("Application is already running")
    state.pending = {}
    state.runtime = state.agent = None
    state.provider_failed = False
    state.connectors = {}
    state.reload_lock = asyncio.Lock()
    async with AsyncExitStack() as resources:
        state.resources = resources
        try:
            if state.configured:
                from dotenv import load_dotenv
                load_dotenv()
                config = state.config_reader()
                state.workspace = config.workspace_path.resolve()
                state.snapshot = config.model_copy(deep=True)
                try:
                    await activate(app, Profile.HTTP, config=config, provider_factory=state.provider_factory,
                                   connector=state.connector)
                except ProviderNotConfiguredError:
                    state.connectors = dict.fromkeys(config.tools.mcp_servers, "inactive: no model configured")
                except ProviderInitializationError:
                    state.provider_failed = True
                    state.connectors = dict.fromkeys(config.tools.mcp_servers, "inactive: provider unavailable")
                    logger.error("Provider initialization failed. Configured settings are available for repair.")
            else:
                scratch = Path(resources.enter_context(TemporaryDirectory(prefix="llm-os-local-")))
                state.workspace = local_workspace(state.selected_workspace or os.getenv("LLM_OS_WORKSPACE"), scratch)
                model = os.getenv("LLM_OS_LOCAL_MODEL")
                if state.local_provider is not None or model:
                    await activate(app, Profile.LOCAL_HTTP, workspace=scratch / "runtime", documents=state.workspace,
                                   provider=state.local_provider, local_model=model)
            yield
        finally:
            try:
                await resources.aclose()
            finally:
                state.resources = state.runtime = state.agent = None
                for future in tuple(state.pending.values()):
                    if not future.done():
                        future.set_exception(HTTPException(503, "Server shutting down"))
                state.pending.clear()


async def reload_runtime(app: FastAPI, config: Config) -> dict:
    """Build an eligible replacement before publishing any new settings."""
    state = app.state
    if state.runtime is not None and not state.runtime.routing_ready:
        raise HTTPException(503, "Routing stopped. Restart the configured server.")
    old = state.runtime.config if state.runtime is not None else state.snapshot
    restart = [part for part in ("channels", "tools", "gateway") if getattr(old, part) != getattr(config, part)]
    if config.workspace_path != old.workspace_path:
        restart.append("agents.defaults.workspace")
    if restart:
        return {"status": "restart_required", "restart_required": restart,
                "changes": [f"Restart required for {name}" for name in restart]}
    runtime = state.runtime
    if runtime is None:
        try:
            await activate(app, Profile.HTTP, config=config, provider_factory=state.provider_factory,
                           connector=state.connector)
        except Exception as exc:
            raise HTTPException(422, "Cannot initialize selected provider") from exc
        state.snapshot = config.model_copy(deep=True)
        return {"status": "reloaded", "changes": ["model initialized"]}
    if state.pending or runtime.agent.busy:
        raise HTTPException(409, "Runtime is busy. Retry reload after active work completes.")
    try:
        changes = await runtime.replace_settings(config, state.provider_factory)
    except Exception as exc:
        raise HTTPException(422, "Cannot initialize selected provider") from exc
    return {"status": "reloaded", "changes": changes}
