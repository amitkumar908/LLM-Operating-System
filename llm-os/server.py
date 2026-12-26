"""
llm os — Headless FastAPI Server (Native MessageBus Channel)
=============================================================
Acts as a first-class nanobot channel by publishing user prompts to the
MessageBus and awaiting the agent's outbound response.  The full ReAct
loop (tool calling, multi-step reasoning) runs natively.

Usage:
    python server.py
    # Local read-only profile. See README for the configured profile.
"""

from __future__ import annotations

import asyncio
import mimetypes
import os
import re
import stat
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
import uvicorn
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from loguru import logger
from pydantic import BaseModel, Field, ValidationError

# ---------------------------------------------------------------------------
# nanobot internals — exact imports matching v0.1.4 source
# ---------------------------------------------------------------------------
from nanobot.agent.loop import AgentLoop
from nanobot.agent.tools.filesystem import _resolve_path
from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.bus.events import InboundMessage, OutboundMessage
from nanobot.bus.queue import MessageBus
from nanobot.config.loader import get_config_path, load_config, save_config
from nanobot.config.schema import Config
from nanobot.providers.base import LLMProvider
from nanobot.providers.registry import find_by_name
from nanobot.session.manager import SessionManager
from nanobot.utils.helpers import sync_workspace_templates


# ---------------------------------------------------------------------------
# Provider factory — mirrors nanobot.cli.commands._make_provider()
# ---------------------------------------------------------------------------
class ProviderNotConfiguredError(ValueError):
    """No provider credentials were configured for this profile."""


def _make_provider(config: Config) -> LLMProvider:
    """Create the LiteLLM provider from the loaded nanobot config."""
    model = config.agents.defaults.model
    provider_name = config.get_provider_name(model)
    p = config.get_provider(model)

    spec = find_by_name(provider_name)
    if (
        not model.startswith("bedrock/")
        and not (p and p.api_key)
        and not (spec and spec.is_oauth)
    ):
        logger.error("No API key configured for provider '{}'. Check ~/.nanobot/config.json", provider_name)
        raise ProviderNotConfiguredError("Provider credentials are missing")

    from nanobot.providers.litellm_provider import LiteLLMProvider

    return LiteLLMProvider(
        api_key=p.api_key if p else None,
        api_base=config.get_api_base(model),
        default_model=model,
        extra_headers=p.extra_headers if p else None,
        provider_name=provider_name,
    )


# ---------------------------------------------------------------------------
# Boot the AgentLoop
# ---------------------------------------------------------------------------
def _boot_agent(config: Config) -> AgentLoop:
    """Instantiate a fully-wired AgentLoop ready for bus-based routing."""
    from nanobot.cron.service import CronService

    provider = _make_provider(config)
    sync_workspace_templates(config.workspace_path)
    bus = MessageBus()
    session_manager = SessionManager(config.workspace_path)

    cron_store = config.workspace_path / "cron" / "jobs.json"
    cron = CronService(cron_store)

    agent = AgentLoop(
        bus=bus,
        provider=provider,
        workspace=config.workspace_path,
        model=config.agents.defaults.model,
        temperature=config.agents.defaults.temperature,
        max_tokens=config.agents.defaults.max_tokens,
        max_iterations=config.agents.defaults.max_tool_iterations,
        memory_window=config.agents.defaults.memory_window,
        reasoning_effort=config.agents.defaults.reasoning_effort,
        brave_api_key=config.tools.web.search.api_key or None,
        web_proxy=config.tools.web.proxy or None,
        exec_config=config.tools.exec,
        cron_service=cron,
        restrict_to_workspace=config.tools.restrict_to_workspace,
        session_manager=session_manager,
        mcp_servers=config.tools.mcp_servers,
        channels_config=config.channels,
    )

    logger.info(
        "AgentLoop booted — model={} workspace={}",
        agent.model,
        config.workspace_path,
    )
    return agent


# ---------------------------------------------------------------------------
# Outbound dispatcher — routes bus responses to waiting HTTP requests
# ---------------------------------------------------------------------------
async def _outbound_dispatcher(bus: MessageBus, pending: dict[str, asyncio.Future[str]]) -> None:
    """Continuously consume outbound messages and resolve pending futures.

    This mirrors ChannelManager._dispatch_outbound() but instead of routing
    to Telegram/Discord/etc, it resolves per-request asyncio.Futures.
    """
    logger.info("Outbound dispatcher started")
    while True:
        try:
            msg: OutboundMessage = await asyncio.wait_for(
                bus.consume_outbound(), timeout=1.0,
            )
        except asyncio.TimeoutError:
            continue
        except asyncio.CancelledError:
            logger.info("Outbound dispatcher shutting down")
            break

        # Skip progress / tool-hint streaming events — we only want the
        # final response that signals the ReAct loop has completed.
        if msg.metadata.get("_progress"):
            logger.debug("Skipping progress message for {}:{}", msg.channel, msg.chat_id)
            continue

        # Build the session key the same way InboundMessage.session_key works:
        # "{channel}:{chat_id}" — but our requests use session_key_override,
        # so the agent's OutboundMessage carries the original channel + chat_id
        # that we embedded.  Since we set chat_id = session_key, we can look
        # it up directly.
        session_key = msg.chat_id
        future = pending.get(session_key)
        if future and not future.done():
            future.set_result(msg.content or "")
            logger.debug("Resolved pending future for {}", session_key)
        else:
            logger.debug("No pending future for {} (unsolicited outbound)", session_key)


# The local profile mounts only read operations and keeps agent state in scratch space.
core = APIRouter()
administration = APIRouter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = app.state
    state.pending = {}
    state.connectors = {}
    state.agent = None
    async with AsyncExitStack() as stack:
        if state.configured:
            from dotenv import load_dotenv

            load_dotenv()
            config = load_config()
            state.workspace = config.workspace_path.resolve()
            try:
                state.agent = _boot_agent(config)
            except ProviderNotConfiguredError:
                state.connectors = dict.fromkeys(config.tools.mcp_servers, "inactive: no model configured")
            else:
                state.connectors = await connect_mcp_servers(
                    config.tools.mcp_servers, state.agent.tools, stack,
                )
                state.agent._mcp_connected = True
                from nanobot.agent.tool_router import ToolRouter

                state.agent.router = ToolRouter(state.agent.tools, state.workspace)
                await state.agent.router.initialize()
        else:
            scratch = Path(stack.enter_context(TemporaryDirectory(prefix="llm-os-local-")))
            selected = state.selected_workspace or os.environ.get("LLM_OS_WORKSPACE")
            if selected:
                selected_path = Path(selected)
                if os.name == "nt" and selected_path.drive.startswith("\\"):
                    raise ValueError("LLM_OS_WORKSPACE must be a local directory")
                state.workspace = selected_path.resolve(strict=True)
                if not state.workspace.is_dir():
                    raise ValueError("LLM_OS_WORKSPACE must be an existing directory")
            else:
                state.workspace = scratch / "workspace"
                state.workspace.mkdir()

            provider = state.local_provider
            model = os.environ.get("LLM_OS_LOCAL_MODEL")
            if provider is None and model:
                from nanobot.providers.custom_provider import CustomProvider

                client = await stack.enter_async_context(httpx.AsyncClient(trust_env=False, follow_redirects=False))
                provider = CustomProvider(api_base="http://127.0.0.1:11434/v1", default_model=model, http_client=client)
            if provider is not None:
                runtime = scratch / "runtime"
                state.agent = AgentLoop(
                    bus=MessageBus(), provider=provider, workspace=runtime,
                    read_only_root=state.workspace, restrict_to_workspace=True,
                    session_manager=SessionManager(runtime, migrate_legacy=False),
                )

        agent = state.agent
        tasks = []
        if agent is not None:
            tasks = [
                asyncio.create_task(agent.run(), name="agent-run"),
                asyncio.create_task(_outbound_dispatcher(agent.bus, state.pending), name="outbound-dispatcher"),
            ]
        try:
            yield
        finally:
            if agent is not None:
                agent.stop()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                await agent.cancel_pending()
            for future in state.pending.values():
                if not future.done():
                    future.set_exception(HTTPException(503, "Server shutting down"))
            state.pending.clear()
            state.agent = None


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------
class ExecuteRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="The user prompt to send to the agent.")
    user_id: str = Field(
        default="default",
        min_length=1,
        description="Unique identifier for the user / session.",
    )


class ExecuteResponse(BaseModel):
    response: str = Field(..., description="The agent's text response.")
    user_id: str = Field(..., description="Echo of the requesting user_id.")
    session_key: str = Field(..., description="The session key used for this interaction.")


# ---------------------------------------------------------------------------
# POST /execute — Native MessageBus routing
# ---------------------------------------------------------------------------
REQUEST_TIMEOUT_SECONDS = 900.0  # 15 minutes max for multi-step pipelines


@core.post("/execute", response_model=ExecuteResponse)
async def execute(req: ExecuteRequest, request: Request):
    """Publish a prompt to the MessageBus and await the agent's response.

    The full ReAct loop (tool calling, multi-step reasoning) runs natively
    inside the AgentLoop.  This endpoint blocks until the final response is
    produced or the timeout is reached.
    """
    agent = request.app.state.agent
    pending = request.app.state.pending
    if agent is None:
        raise HTTPException(503, "No model configured for this profile")

    # Build a unique session key so concurrent requests don't collide.
    # Format: "api:{user_id}:{short_uuid}"
    unique_id = uuid4().hex[:8]
    session_key = f"api:{req.user_id}:{unique_id}"

    # Create a future that the outbound dispatcher will resolve
    loop = asyncio.get_running_loop()
    future: asyncio.Future[str] = loop.create_future()
    pending[session_key] = future

    try:
        # Publish the user's prompt to the bus as a native InboundMessage.
        # The AgentLoop.run() background task will pick it up.
        await agent.bus.publish_inbound(
            InboundMessage(
                channel="api",
                sender_id=req.user_id,
                chat_id=session_key,         # Embed session_key as chat_id for correlation
                content=req.prompt,
                session_key_override=session_key,
            )
        )

        # Wait for the ReAct loop to finish and the dispatcher to resolve our future
        response_text = await asyncio.wait_for(future, timeout=REQUEST_TIMEOUT_SECONDS)

    except asyncio.TimeoutError:
        logger.warning("Request timed out for session_key={}", session_key)
        raise HTTPException(
            status_code=504,
            detail=f"Agent did not respond within {REQUEST_TIMEOUT_SECONDS}s. "
                   "The task may still be running — try a simpler prompt or increase the timeout.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected error for session_key={}", session_key)
        raise HTTPException(
            status_code=500,
            detail=f"Agent processing error: {exc}",
        ) from exc
    finally:
        pending.pop(session_key, None)

    return ExecuteResponse(
        response=response_text,
        user_id=req.user_id,
        session_key=session_key,
    )


# ---------------------------------------------------------------------------
# Health-check endpoint
# ---------------------------------------------------------------------------
@core.get("/health")
async def health(request: Request):
    """Basic health check."""
    state = request.app.state
    return {
        "status": "ok",
        "profile": "configured" if state.configured else "local-read-only",
        "agent_ready": state.agent is not None,
        "model": state.agent.model if state.agent else None,
        "bus_routing": state.agent is not None,
        "connectors": state.connectors,
    }


# ---------------------------------------------------------------------------
# Configuration endpoints
# ---------------------------------------------------------------------------
_SENSITIVE_KEYS = {
    "apiKey", "api_key", "token", "appSecret",
    "clientSecret", "secret", "imapPassword",
    "smtpPassword", "accessToken", "botToken",
    "appToken", "clawToken", "accessToken",
}


def _mask_keys(obj, sensitive=_SENSITIVE_KEYS):
    """Recursively mask sensitive string values."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in sensitive and isinstance(v, str) and v:
                obj[k] = v[:4] + "•" * max(len(v) - 4, 0)
            else:
                _mask_keys(v, sensitive)
    elif isinstance(obj, list):
        for item in obj:
            _mask_keys(item, sensitive)


def _deep_merge(base: dict, patch: dict) -> dict:
    """Recursively merge *patch* into *base* (patch wins). Mutates *base*."""
    for key, value in patch.items():
        if (
            key in base
            and isinstance(base[key], dict)
            and isinstance(value, dict)
        ):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


@administration.get("/config")
async def get_config():
    """Return the current config as JSON (API keys masked)."""
    config = load_config()
    data = config.model_dump(by_alias=True)
    _mask_keys(data)
    return data


class ConfigUpdateRequest(BaseModel):
    patch: dict  # Partial config in camelCase


@administration.put("/config")
async def update_config(req: ConfigUpdateRequest):
    """Deep-merge the patch into the current config and persist."""
    config = load_config()
    current = config.model_dump(by_alias=True)
    _deep_merge(current, req.patch)

    try:
        updated = Config.model_validate(current)
    except ValidationError as e:
        raise HTTPException(422, detail=e.errors())

    save_config(updated)
    return {"status": "saved", "path": str(get_config_path())}


@administration.post("/config/reload")
async def reload_config(request: Request):
    """Re-read config.json and hot-patch the running AgentLoop."""
    _agent = request.app.state.agent
    if _agent is None:
        raise HTTPException(503, "Agent not initialized")

    config = load_config()
    changes: list[str] = []

    new_model = config.agents.defaults.model
    if _agent.model != new_model:
        _agent.model = new_model
        changes.append(f"model → {new_model}")

    if _agent.temperature != config.agents.defaults.temperature:
        _agent.temperature = config.agents.defaults.temperature
        changes.append(f"temperature → {config.agents.defaults.temperature}")

    if _agent.max_tokens != config.agents.defaults.max_tokens:
        _agent.max_tokens = config.agents.defaults.max_tokens
        changes.append(f"max_tokens → {config.agents.defaults.max_tokens}")

    new_provider = _make_provider(config)
    if (
        new_provider._api_key != _agent.provider._api_key
        or new_provider._api_base != _agent.provider._api_base
    ):
        _agent.provider = new_provider
        changes.append("provider re-instantiated")

    return {
        "status": "reloaded",
        "changes": changes or ["no changes detected"],
    }


# ---------------------------------------------------------------------------
# Google OAuth endpoints
# ---------------------------------------------------------------------------
class GoogleAuthRequest(BaseModel):
    email: str
    service: str = "gmail"  # gmail | calendar | drive


@administration.post("/auth/google/start")
async def start_google_auth(req: GoogleAuthRequest, request: Request):
    """Invoke the MCP auth tool directly and return the OAuth URL."""
    _agent = request.app.state.agent
    if _agent is None:
        raise HTTPException(503, "Agent not initialized")

    auth_tool = _agent.tools.get("mcp_google_workspace_mcp_start_google_auth")
    if auth_tool is None:
        raise HTTPException(501, "Google Workspace MCP not connected")

    result = await auth_tool.execute(
        user_google_email=req.email,
        service_name=req.service,
    )

    match = re.search(
        r'(https://accounts\.google\.com/o/oauth2/auth\?[^\s\)]+)',
        str(result),
    )
    if not match:
        raise HTTPException(502, f"MCP tool did not return an OAuth URL: {result}")

    return {"auth_url": match.group(1)}


@administration.get("/auth/google/status")
async def google_auth_status():
    """Check if OAuth tokens exist (the MCP server caches them locally)."""
    token_dir = Path.home() / ".workspace-mcp" / "tokens"
    connected = token_dir.exists() and any(token_dir.glob("*.json"))
    return {"connected": connected, "token_dir": str(token_dir)}


# ---------------------------------------------------------------------------
# Workspace file-browser endpoints
# ---------------------------------------------------------------------------
@contextmanager
def _workspace_target(request: Request, path: str):
    root = request.app.state.workspace
    try:
        yield root, _resolve_path(str(root / path), workspace=root, allowed_dir=root)
    except PermissionError as exc:
        raise HTTPException(403, "Workspace access denied") from exc
    except (FileNotFoundError, NotADirectoryError) as exc:
        raise HTTPException(404, "Path not found") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, "Invalid workspace path") from exc
    except OSError as exc:
        raise HTTPException(503, "Workspace temporarily unavailable") from exc


@core.get("/workspace/files")
def list_workspace_files(request: Request, path: str = ""):
    """Return browser paths with URL-style separators on every host."""
    with _workspace_target(request, path) as (root, target):
        info = target.stat()
        relative = target.relative_to(root).as_posix()
        if stat.S_ISREG(info.st_mode):
            return {
                "type": "file", "name": target.name, "path": relative, "size": info.st_size,
                "modified": datetime.fromtimestamp(info.st_mtime).isoformat(),
                "mime": mimetypes.guess_type(target.name)[0] or "application/octet-stream",
            }
        if not stat.S_ISDIR(info.st_mode):
            raise HTTPException(404, "Directory not found")

        entries = []
        for child in sorted(target.iterdir()):
            try:
                resolved = _resolve_path(str(child), workspace=root, allowed_dir=root)
                info = resolved.stat()
            except (OSError, RuntimeError, ValueError):
                continue
            directory = stat.S_ISDIR(info.st_mode)
            children = None
            if directory:
                try:
                    with os.scandir(resolved) as contents:
                        children = sum(1 for _ in contents)
                except OSError:
                    pass  # The directory itself is visible, but its count is unknown.
            entries.append({
                "type": "directory" if directory else "file", "name": child.name,
                "path": child.relative_to(root).as_posix(), "size": None if directory else info.st_size,
                "modified": datetime.fromtimestamp(info.st_mtime).isoformat(),
                "mime": None if directory else mimetypes.guess_type(child.name)[0], "children": children,
            })
        return {"type": "directory", "path": relative, "entries": entries}


_TEXT_EXTENSIONS = {".md", ".json", ".txt", ".py", ".yaml", ".yml", ".toml", ".sh", ".log", ".html", ".css", ".js", ".ts", ".tsx"}
_MAX_PREVIEW_CHARS = 1_048_576


@core.get("/workspace/files/read")
def read_workspace_file(request: Request, path: str, download: bool = False):
    """Read a bounded text preview or stream a file download."""
    with _workspace_target(request, path) as (_, target):
        if not stat.S_ISREG(target.stat().st_mode):
            raise HTTPException(404, "File not found")
        mime = mimetypes.guess_type(target.name)[0] or ""
        if download or not (mime.startswith("text/") or target.suffix.lower() in _TEXT_EXTENSIONS):
            return FileResponse(target, filename=target.name)
        with target.open(encoding="utf-8", errors="replace") as stream:
            content = stream.read(_MAX_PREVIEW_CHARS + 1)
        if len(content) > _MAX_PREVIEW_CHARS:
            content = content[:_MAX_PREVIEW_CHARS] + "\n\n... (truncated at 1,048,576 characters)"
        return PlainTextResponse(content)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def create_app(
    *, configured: bool = False, workspace: Path | None = None,
    local_provider: LLMProvider | None = None,
) -> FastAPI:
    application = FastAPI(title="llm os", version="2.0.0", lifespan=lifespan)
    application.state.configured = configured
    application.state.selected_workspace = workspace
    application.state.local_provider = local_provider
    application.include_router(core)
    if configured:
        application.include_router(administration)
    return application


app = create_app()

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Start the loopback LLM OS API")
    parser.add_argument("--configured", action="store_true", help="Use your nanobot config and its enabled tools")
    options = parser.parse_args()
    uvicorn.run(create_app(configured=True) if options.configured else app, host="127.0.0.1", port=8000)
