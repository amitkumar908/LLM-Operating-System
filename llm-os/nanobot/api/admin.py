"""Trusted operator settings and OAuth routes."""

import hmac

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

from nanobot.api.lifecycle import reload_runtime
from nanobot.api.model_discovery import BASE, inventory
from nanobot.api.security import require_owner
from nanobot.config.schema import AgentDefaults, Config, ExecutionLimits
from nanobot.permissions.policy import C, decide
from nanobot.permissions.workspace import Workspace
from nanobot.runtime import make_provider, provider_selection

router = APIRouter()
status_router = APIRouter()


class PublicProvider(BaseModel):
    configured: bool


class PublicDefaults(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    model: str
    provider: str
    temperature: float
    max_tokens: int
    max_tool_iterations: int
    execution: ExecutionLimits
    memory_window: int
    reasoning_effort: str | None


class PublicAgents(BaseModel):
    defaults: PublicDefaults


class PublicSettings(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    migration_required: bool
    agents: PublicAgents
    providers: dict[str, PublicProvider]


def revision(state, config):
    payload = config.model_dump_json().encode() + bytes([config.migration_required])
    return '"' + hmac.digest(state.settings_key, payload, "sha256").hex() + '"'


def match_revision(request, config):
    expected = request.headers.get("if-match")
    if expected is not None and expected != revision(request.app.state, config):
        raise HTTPException(409, "Settings changed. Refresh saved settings before editing again.")


@status_router.get("/settings/status")
async def settings_status(request: Request):
    from nanobot.api.execution import health

    state = request.app.state
    require_owner(request)
    info = await health(request, workspace=True)
    result = dict(
        version=request.app.version,
        **info,
        database_open=state.history.lease is not None,
        endpoint=BASE,
        endpoint_valid=True,
        restart_required=False,
        unapplied=False,
        effective=None,
        staged_workspace=None,
        cloud_enabled="cloud" in state.enabled,
        defaults=PublicDefaults(**AgentDefaults().model_dump()).model_dump(by_alias=True),
    )
    if state.configured:
        saved = read_settings(request)
        active = state.runtime.config if state.runtime else state.snapshot
        result.update(
            endpoint_valid=saved.providers.custom.api_base in (None, "", BASE + "/v1"),
            restart_required=saved.workspace_path != active.workspace_path
            or any(
                getattr(saved, k) != getattr(active, k) for k in ("channels", "tools", "gateway")
            ),
            staged_workspace=saved.workspace_path.name,
            unapplied=(
                saved.agents.defaults != active.agents.defaults
                or provider_selection(saved, state.provider_factory)
                != provider_selection(active, state.provider_factory)
            ),
        )
        if state.runtime:
            result["effective"] = PublicDefaults(**active.agents.defaults.model_dump()).model_dump(
                by_alias=True
            )
    elif state.agent is not None:
        agent = state.agent
        result["effective"] = PublicDefaults(
            model=agent.model,
            provider="custom",
            temperature=agent.temperature,
            max_tokens=agent.max_tokens,
            max_tool_iterations=agent.max_iterations,
            memory_window=agent.memory_window,
            reasoning_effort=agent.reasoning_effort,
            execution=agent.limits,
        ).model_dump(by_alias=True)
    return result


@router.get("/config", response_model=PublicSettings)
async def get_config(request: Request, response: Response):
    state = request.app.state
    with state.audit.operation(
        C.CONFIG_READ, decide(C.CONFIG_READ, operator=True, configured=state.configured), "settings"
    ):
        config = read_settings(request)
        response.headers["ETag"] = revision(state, config)
        return PublicSettings(
            migration_required=config.migration_required,
            agents=PublicAgents(
                defaults=PublicDefaults(**config.agents.defaults.model_dump(by_alias=True))
            ),
            providers={k: PublicProvider(configured=bool(v.api_key)) for k, v in config.providers},
        )


def apply_patch(config, patch):
    data = config.model_dump(by_alias=True)
    for section, value in patch.items():
        if not isinstance(value, dict):
            raise HTTPException(422, "Invalid settings field")
        if (
            section == "agents"
            and set(value) == {"defaults"}
            and isinstance(value["defaults"], dict)
        ):
            if set(value["defaults"]) - (
                {f.alias for f in PublicDefaults.model_fields.values()} | {"workspace"}
            ):
                raise HTTPException(422, "Unsupported agent setting")
            updates = dict(value["defaults"])
            if "execution" in updates:
                limits = updates["execution"]
                if not isinstance(limits, dict):
                    raise HTTPException(422, "Invalid execution settings")
                updates["execution"] = {**data["agents"]["defaults"]["execution"], **limits}
            data["agents"]["defaults"].update(updates)
        elif section == "providers":
            for name, fields in value.items():
                if (
                    name not in data["providers"]
                    or not isinstance(fields, dict)
                    or set(fields) != {"apiKey"}
                ):
                    raise HTTPException(422, "Unsupported provider setting")
                key = fields["apiKey"]
                if not isinstance(key, str) or len(key) > 4096 or "•" in key or "*" in key:
                    raise HTTPException(422, "Enter a new credential")
                data["providers"][name]["apiKey"] = key
        else:
            raise HTTPException(422, "Unsupported settings section")
    return data


class ConfigUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patch: dict  # Partial config in camelCase


@router.put("/config")
async def update_config(req: ConfigUpdateRequest, request: Request, response: Response):
    """Validate a changed provider before replacing the boot configuration."""
    state = request.app.state
    decision = decide(C.CONFIG_UPDATE, operator=True, configured=state.configured)
    with state.audit.operation(C.CONFIG_UPDATE, decision, "settings"):
        async with state.reload_lock:
            require_owner(request)
            saved = await save_patch(req.patch, request)
            response.headers["ETag"] = revision(state, saved)
    return {"status": "saved"}


async def save_patch(patch, request):
    state = request.app.state
    config = read_settings(request)
    match_revision(request, config)
    current = apply_patch(config, patch)
    try:
        updated = Config.model_validate(current, extra="forbid")
    except ValidationError as exc:
        raise HTTPException(422, "Invalid settings patch") from exc
    fields = patch.get("agents", {}).get("defaults", {})
    defaults = updated.agents.defaults
    for key, value, maximum in (
        ("maxTokens", defaults.max_tokens, 32768),
        ("memoryWindow", defaults.memory_window, 8192),
        ("maxToolIterations", defaults.max_tool_iterations, 256),
    ):
        if key in fields and value > maximum:
            raise HTTPException(422, "Setting exceeds the desktop limit")
    if "execution" in fields or "maxTokens" in fields:
        limits = defaults.execution
        if min(defaults.max_tokens, limits.output_tokens) >= min(
            limits.context_tokens, limits.task_tokens
        ):
            raise HTTPException(422, "Leave token budget for the input as well as the output")
    if request.headers.get("if-match") or state.provider_factory is make_provider:
        if "reasoningEffort" in fields or ("provider" in fields and defaults.provider != "custom"):
            raise HTTPException(422, "Unsupported desktop provider or parameter")
        if {"provider", "model"} & fields.keys():
            if defaults.provider != "custom" or updated.providers.custom.api_base not in (
                None,
                "",
                BASE + "/v1",
            ):
                raise HTTPException(422, "Select the fixed loopback provider")
            result = await inventory(state, defaults.model)
            if result["declares_tools"] is not True:
                raise HTTPException(
                    422, "Select an installed model advertising completion and tools"
                )
            if read_settings(request) != config:
                raise HTTPException(409, "Settings changed during discovery. Refresh and retry.")
        if "workspace" in fields:
            if not updated.workspace_path.is_absolute():
                raise HTTPException(422, "Enter an absolute local workspace directory")
            try:
                Workspace(updated.workspace_path).pin()
            except (OSError, ValueError, RuntimeError):
                raise HTTPException(
                    422, "Select an existing permitted local workspace directory"
                ) from None
    if updated.agents.defaults.workspace != config.agents.defaults.workspace:
        try:
            Workspace(updated.workspace_path)  # A future directory can be staged for restart.
        except (OSError, RuntimeError, ValueError) as exc:
            raise HTTPException(422, "Invalid workspace directory") from exc
    if provider_selection(updated, state.provider_factory) != provider_selection(
        config, state.provider_factory
    ):
        try:
            candidate = state.provider_factory(updated)
            if state.agent is None or candidate is not state.agent.provider:
                await candidate.aclose()
        except Exception as exc:
            raise HTTPException(422, "Cannot initialize selected provider") from exc
        if read_settings(request) != config:
            raise HTTPException(409, "Settings changed during validation. Refresh and retry.")
    try:
        require_owner(request)
        state.config_writer(updated)
    except OSError as exc:
        raise HTTPException(503, "Cannot save settings file") from exc
    updated._migration_required = False
    return updated


@router.post("/config/reload")
async def reload_config(request: Request):
    """Re-read config.json and hot-patch the running AgentLoop."""
    async with request.app.state.reload_lock:
        require_owner(request)
        config = read_settings(request)
        match_revision(request, config)
        state = request.app.state
        with state.audit.operation(
            C.CONFIG_UPDATE,
            decide(C.CONFIG_UPDATE, operator=True, configured=state.configured),
            "settings",
        ):
            return await reload_runtime(request.app, config)


def read_settings(request: Request) -> Config:
    try:
        return request.app.state.config_reader()
    except OSError as exc:
        raise HTTPException(503, "Settings storage unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, "Cannot read a valid settings file") from exc


# ---------------------------------------------------------------------------
# Google OAuth endpoints
# ---------------------------------------------------------------------------
class GoogleAuthRequest(BaseModel):
    email: str
    service: str = "gmail"  # gmail | calendar | drive


@router.post("/auth/google/start")
async def start_google_auth(req: GoogleAuthRequest, request: Request):
    raise HTTPException(501, "Google integration disabled")


@router.get("/auth/google/status")
async def google_auth_status():
    return {"connected": False}
