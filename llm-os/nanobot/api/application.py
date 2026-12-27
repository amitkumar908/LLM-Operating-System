"""FastAPI composition: transport dependencies and the routers exposed by each profile."""

from collections.abc import Callable
from pathlib import Path
from secrets import token_bytes

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.api import actions, admin, execution, library, model_discovery, palette, runs, security
from nanobot.api import workspace as workspace_routes
from nanobot.api.lifecycle import lifespan
from nanobot.config.loader import load_config, save_config
from nanobot.config.schema import Config
from nanobot.permissions.network import local_client
from nanobot.providers.base import LLMProvider
from nanobot.runtime import make_provider


def read_config() -> Config:
    return load_config(strict=True)


def create_app(
    *, configured: bool = False, workspace: Path | None = None, local_provider: LLMProvider | None = None,
    config_reader: Callable[[], Config] | None = None, config_writer: Callable[[Config], None] = save_config,
    provider_factory: Callable[[Config], LLMProvider] | None = None, connector=None, rehearsal: bool = False, trusted_origins=security.DEV_ORIGINS,
    cloud_transport: httpx.AsyncBaseTransport | None = None, history_directory: Path | None = None,
    rehearsal_id: str | None = None,
) -> FastAPI:
    application = FastAPI(title="llm os", version="2.0.0", lifespan=lifespan)
    state = application.state
    if rehearsal and (workspace is not None or configured):
        raise ValueError("Rehearsal requires a fresh workspace")
    if any(not security.HOST.fullmatch(origin.removeprefix("http://")) or not origin.startswith("http://")
           for origin in trusted_origins):
        raise ValueError("Trusted origins must be loopback HTTP origins")
    if rehearsal_id and not rehearsal:
        raise ValueError("Restartable rehearsal requires the rehearsal profile")
    state.rehearsal_id = rehearsal_id
    state.rehearsal = rehearsal
    state.inventory_client = local_client
    state.settings_key = token_bytes(32)
    state.cloud_transport = cloud_transport
    application.add_middleware(security.LocalAdmission, origins=frozenset(trusted_origins))

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc):
        return JSONResponse({"detail": "Invalid request fields"}, status_code=422,
                            headers={"X-Agent-Error": "invalid_request"})

    application.include_router(model_discovery.router)
    application.include_router(admin.status_router)
    application.include_router(security.router)
    application.include_router(actions.router)
    state.configured = configured
    state.history_directory = history_directory
    application.include_router(library.router)
    application.include_router(palette.router)
    application.include_router(runs.router)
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
