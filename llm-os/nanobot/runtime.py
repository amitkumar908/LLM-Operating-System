"""Composition and lifetime of the agent shared by the HTTP, CLI and gateway adapters."""

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from loguru import logger

from nanobot.agent.loop import AgentLoop
from nanobot.agent.tools.mcp import connect_mcp_servers
from nanobot.bus.queue import MessageBus
from nanobot.config.loader import get_data_dir
from nanobot.config.schema import Config
from nanobot.cron.service import CronService
from nanobot.providers.base import LLMProvider
from nanobot.providers.registry import find_by_name
from nanobot.session.manager import SessionManager
from nanobot.utils.helpers import sync_workspace_templates


class Profile(StrEnum):
    LOCAL_HTTP = "local-read-only"
    HTTP = "configured"
    CLI = "cli"
    GATEWAY = "gateway"


class ProviderNotConfiguredError(ValueError):
    """The selected model has no configured credentials."""


class ProviderInitializationError(RuntimeError):
    """The configured adapter failed before any runtime resources were acquired."""


def provider_selection(config: Config) -> tuple:
    """Fields that determine the constructed provider, including auto-selection."""
    defaults = config.agents.defaults
    return defaults.model, defaults.provider, config.get_provider_name(), config.get_provider()


def make_provider(config: Config) -> LLMProvider:
    defaults = config.agents.defaults
    model = defaults.model
    name = config.get_provider_name(model)
    settings = config.get_provider(model)
    if defaults.provider != "auto" and name is None:
        raise ValueError("Unknown provider selection")
    if name == "openai_codex":
        from nanobot.providers.openai_codex_provider import OpenAICodexProvider
        return OpenAICodexProvider(default_model=model)
    if name == "custom":
        from nanobot.providers.custom_provider import CustomProvider
        return CustomProvider(api_key=settings.api_key or "no-key",
                              api_base=config.get_api_base(model) or "http://localhost:8000/v1",
                              default_model=model)
    spec = find_by_name(name)
    if not (model.startswith("bedrock/") or (settings and settings.api_key) or (spec and spec.is_oauth)):
        raise ProviderNotConfiguredError("No API key configured for the selected provider")
    from nanobot.providers.litellm_provider import LiteLLMProvider
    return LiteLLMProvider(api_key=settings.api_key if settings else None,
                           api_base=config.get_api_base(model), default_model=model,
                           extra_headers=settings.extra_headers if settings else None, provider_name=name)


@dataclass
class ProviderBinding:
    provider: LLMProvider

    retired: list[LLMProvider] = field(default_factory=list)

    async def release(self, old: LLMProvider) -> None:
        # Keep ownership until close succeeds, including when a reload is cancelled.
        self.retired.append(old)
        await old.aclose()
        self.retired.remove(old)

    async def close(self) -> None:
        async with AsyncExitStack() as cleanup:
            for provider in [self.provider, *self.retired]:
                cleanup.push_async_callback(provider.aclose)


class Runtime:
    def __init__(self, agent: AgentLoop, config: Config | None, profile: Profile, binding: ProviderBinding | None):
        self.agent = agent
        self.config = config
        self.profile = profile
        self.binding = binding
        self.connectors: dict[str, str] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self._stop_task: asyncio.Task | None = None

    def start_task(self, name: str, coroutine: Coroutine) -> asyncio.Task:
        if self._stop_task is not None or name in self.tasks:
            coroutine.close()
            raise RuntimeError(f"Cannot start {name}: runtime closed or task already exists")
        task = asyncio.create_task(coroutine, name=name)
        self.tasks[name] = task
        return task

    @property
    def routing_ready(self) -> bool:
        return self._stop_task is None and bool(self.tasks) and all(not task.done() for task in self.tasks.values())

    async def replace_settings(self, config: Config, factory: Callable[[Config], LLMProvider]) -> list[str]:
        """Publish a validated, quiescent model binding. Structural changes require restart."""
        if self.config is None or self.binding is None:
            raise ValueError("This profile does not support settings reload")
        defaults = config.agents.defaults
        previous = self.config.agents.defaults
        changed = [key for key in type(defaults).model_fields if getattr(previous, key) != getattr(defaults, key)]
        rebind = provider_selection(self.config) != provider_selection(config)
        snapshot = config.model_copy(deep=True)
        old = self.binding.provider
        candidate = factory(config) if rebind else old
        # No suspension between successful construction and publishing the entire generation.
        self.agent.provider = self.agent.subagents.provider = self.binding.provider = candidate
        for attr in ("model", "temperature", "max_tokens", "reasoning_effort"):
            setattr(self.agent, attr, getattr(defaults, attr))
            setattr(self.agent.subagents, attr, getattr(defaults, attr))
        self.agent.max_iterations = defaults.max_tool_iterations
        self.agent.memory_window = defaults.memory_window
        self.config = snapshot
        if candidate is not old:
            changed.append("provider re-instantiated")
            try:
                await self.binding.release(old)
            except Exception as exc:
                logger.warning("Retired provider cleanup deferred until shutdown ({})", type(exc).__name__)
        return changed or ["no changes detected"]

    def request_stop(self) -> asyncio.Task:
        """Stop admission and share one drain across consumer failure and shutdown."""
        if self._stop_task is None:
            self.agent.stop()
            for task in self.tasks.values():
                task.cancel()
            self._stop_task = asyncio.create_task(self._drain(), name="runtime-drain")
        return self._stop_task

    async def _drain(self) -> None:
        await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        self.tasks.clear()
        await self.agent.cancel_pending()

    async def stop_tasks(self) -> None:
        drain = self.request_stop()
        try:
            await asyncio.shield(drain)
        except asyncio.CancelledError:
            await drain
            raise


@asynccontextmanager
async def open_runtime(
    profile: Profile, *, config: Config | None = None, workspace: Path | None = None,
    documents: Path | None = None, provider: LLMProvider | None = None,
    local_model: str | None = None, provider_factory: Callable[[Config], LLMProvider] | None = None,
    connector=connect_mcp_servers,
) -> AsyncIterator[Runtime]:
    """An injected provider is borrowed. Every constructed provider belongs to this scope."""
    async with AsyncExitStack() as stack:
        binding = None
        local = profile == Profile.LOCAL_HTTP
        if local:
            if workspace is None or documents is None:
                raise ValueError("A local runtime requires separate document and runtime directories")
            if provider is None:
                if not local_model:
                    raise ProviderNotConfiguredError("No local model selected")
                import httpx

                from nanobot.providers.custom_provider import CustomProvider
                client = await stack.enter_async_context(httpx.AsyncClient(trust_env=False, follow_redirects=False))
                provider = CustomProvider(api_base="http://127.0.0.1:11434/v1", default_model=local_model, http_client=client)
            agent = AgentLoop(MessageBus(), provider, workspace, read_only_root=documents,
                              restrict_to_workspace=True, session_manager=SessionManager(workspace, migrate_legacy=False))
        else:
            if config is None or provider is not None:
                raise ValueError("A configured runtime requires a configuration and provider factory")
            config = config.model_copy(deep=True)
            try:
                provider = (provider_factory or make_provider)(config)
            except ProviderNotConfiguredError:
                raise
            except Exception as exc:
                raise ProviderInitializationError("Cannot initialize selected provider") from exc
            # Read the current binding at exit, including successful hot replacements.
            binding = ProviderBinding(provider)
            stack.push_async_callback(binding.close)
            workspace = config.workspace_path
            sync_workspace_templates(workspace)
            defaults = config.agents.defaults
            cron = None
            if profile in (Profile.GATEWAY, Profile.CLI):
                store = workspace if profile == Profile.GATEWAY else get_data_dir()
                cron = CronService(store / "cron" / "jobs.json")
            agent = AgentLoop(
                MessageBus(), provider, workspace, model=defaults.model, temperature=defaults.temperature,
                max_tokens=defaults.max_tokens, max_iterations=defaults.max_tool_iterations,
                memory_window=defaults.memory_window, reasoning_effort=defaults.reasoning_effort,
                brave_api_key=config.tools.web.search.api_key or None, web_proxy=config.tools.web.proxy or None,
                exec_config=config.tools.exec, cron_service=cron, restrict_to_workspace=config.tools.restrict_to_workspace,
                channels_config=config.channels,
            )
        runtime = Runtime(agent, config, profile, binding)
        # Registered after the connector stack so tasks stop before their tools are closed.
        connections = await stack.enter_async_context(AsyncExitStack())
        stack.push_async_callback(runtime.stop_tasks)
        if not local and config.tools.mcp_servers:
            runtime.connectors = await connector(config.tools.mcp_servers, agent.tools, connections)
        if profile == Profile.HTTP:
            from nanobot.agent.tool_router import ToolRouter
            agent.router = ToolRouter(agent.tools, workspace)
            await agent.router.initialize()
        yield runtime
