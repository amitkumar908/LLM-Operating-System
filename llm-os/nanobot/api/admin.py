"""Trusted operator settings and OAuth routes."""

import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ValidationError

from nanobot.api.lifecycle import reload_runtime
from nanobot.config.loader import get_config_path
from nanobot.config.schema import Config
from nanobot.runtime import provider_selection

router = APIRouter()

_SENSITIVE_KEYS = {
    "apiKey", "api_key", "token", "appSecret",
    "clientSecret", "secret", "imapPassword",
    "smtpPassword", "accessToken", "botToken",
    "appToken", "clawToken",
}


def _masked(value: str) -> str:
    return value[:4] + "•" * max(len(value) - 4, 0)


def _mask_keys(obj, sensitive=_SENSITIVE_KEYS):
    """Recursively mask sensitive string values."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in sensitive and isinstance(v, str) and v:
                obj[k] = _masked(v)
            else:
                _mask_keys(v, sensitive)
    elif isinstance(obj, list):
        for item in obj:
            _mask_keys(item, sensitive)


def _deep_merge(base: dict, patch: dict) -> dict:
    """Recursively merge *patch* into *base* (patch wins). Mutates *base*."""
    for key, value in patch.items():
        if key in _SENSITIVE_KEYS and isinstance(value, str) and set(value[4:]) == {"•"}:
            if isinstance(base.get(key), str) and value == _masked(base[key]):
                continue
            raise HTTPException(409, "Refresh settings before editing a masked credential")
        if (
            key in base
            and isinstance(base[key], dict)
            and isinstance(value, dict)
        ):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


@router.get("/config")
async def get_config(request: Request):
    """Return the current config as JSON (API keys masked)."""
    config = read_settings(request)
    data = config.model_dump(by_alias=True)
    _mask_keys(data)
    return data


class ConfigUpdateRequest(BaseModel):
    patch: dict  # Partial config in camelCase


@router.put("/config")
async def update_config(req: ConfigUpdateRequest, request: Request):
    """Validate a changed provider before replacing the boot configuration."""
    state = request.app.state
    async with state.reload_lock:
        config = read_settings(request)
        current = config.model_dump(by_alias=True)
        _deep_merge(current, req.patch)
        try:
            updated = Config.model_validate(current, extra="forbid")
        except ValidationError as exc:
            raise HTTPException(422, "Invalid settings patch") from exc
        if updated.agents.defaults.workspace != config.agents.defaults.workspace:
            try:
                root = updated.workspace_path.absolute()
                if any(folder.exists() and not folder.is_dir() for folder in (root, *root.parents)):
                    raise ValueError("Workspace requires a directory")
            except (OSError, RuntimeError, ValueError) as exc:
                raise HTTPException(422, "Invalid workspace directory") from exc
        if provider_selection(updated) != provider_selection(config):
            try:
                candidate = state.provider_factory(updated)
                if state.agent is None or candidate is not state.agent.provider:
                    await candidate.aclose()
            except Exception as exc:
                raise HTTPException(422, "Cannot initialize selected provider") from exc
            if read_settings(request) != config:
                raise HTTPException(409, "Settings changed during validation. Refresh and retry.")
        try:
            state.config_writer(updated)
        except OSError as exc:
            raise HTTPException(503, "Cannot save settings file") from exc
    return {"status": "saved", "path": str(get_config_path())}


@router.post("/config/reload")
async def reload_config(request: Request):
    """Re-read config.json and hot-patch the running AgentLoop."""
    async with request.app.state.reload_lock:
        config = read_settings(request)
        return await reload_runtime(request.app, config)


def read_settings(request: Request) -> Config:
    try:
        return request.app.state.config_reader()
    except (OSError, ValueError) as exc:
        raise HTTPException(422, "Cannot read a valid settings file") from exc


# ---------------------------------------------------------------------------
# Google OAuth endpoints
# ---------------------------------------------------------------------------
class GoogleAuthRequest(BaseModel):
    email: str
    service: str = "gmail"  # gmail | calendar | drive


@router.post("/auth/google/start")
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


@router.get("/auth/google/status")
async def google_auth_status():
    """Check if OAuth tokens exist (the MCP server caches them locally)."""
    token_dir = Path.home() / ".workspace-mcp" / "tokens"
    connected = token_dir.exists() and any(token_dir.glob("*.json"))
    return {"connected": connected, "token_dir": str(token_dir)}
