"""FastAPI composition: transport dependencies and the routers exposed by each profile."""

from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI

from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.api import admin, execution
from nanobot.api import workspace as workspace_routes
from nanobot.api.lifecycle import lifespan
from nanobot.config.loader import load_config, save_config
from nanobot.config.schema import Config
from nanobot.providers.base import LLMProvider
from nanobot.runtime import make_provider


def read_config() -> Config:
    return load_config(strict=True)


def create_app(
    *, configured: bool = False, workspace: Path | None = None, local_provider: LLMProvider | None = None,
    config_reader: Callable[[], Config] | None = None, config_writer: Callable[[Config], None] = save_config,
    provider_factory: Callable[[Config], LLMProvider] | None = None, connector=None,
) -> FastAPI:
    application = FastAPI(title="llm os", version="2.0.0", lifespan=lifespan)
    state = application.state
    state.configured = configured
    state.selected_workspace = workspace
    state.local_provider = local_provider
    state.config_reader = config_reader or read_config
    state.config_writer = config_writer
    state.provider_factory = provider_factory or make_provider
    state.connector = connector or connect_mcp_servers
    application.include_router(execution.router)
    application.include_router(workspace_routes.router)
    if configured:
        application.include_router(admin.router)
    return application
