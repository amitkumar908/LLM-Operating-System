"""MCP client: connects to MCP servers and wraps their tools as native nanobot tools."""

import asyncio
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

from loguru import logger

from nanobot.agent.tools.base import Tool
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.config.schema import MCPServerConfig


class MCPToolWrapper(Tool):
    """Wraps a single MCP server tool as a nanobot Tool."""

    def __init__(self, session, server_name: str, tool_def, tool_timeout: int = 30, *, failed=None):
        self._session = session
        self._original_name = tool_def.name
        self._name = f"mcp_{server_name}_{tool_def.name}"
        self._description = tool_def.description or tool_def.name
        self._parameters = tool_def.inputSchema or {"type": "object", "properties": {}}
        self._tool_timeout = tool_timeout
        self._failed = failed

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def parameters(self) -> dict[str, Any]:
        return self._parameters

    async def _execute(self, **kwargs: Any) -> str:
        if self._failed is not None and self._failed.is_set():
            raise ValueError("Connector unavailable")
        try:
            return await self._call(kwargs)
        except Exception:
            if self._failed is not None:
                self._failed.set()
            raise

    async def _call(self, kwargs) -> str:
        from mcp import types
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(self._original_name, arguments=kwargs),
                timeout=self._tool_timeout,
            )
        except asyncio.TimeoutError:
            logger.warning("MCP tool '{}' timed out after {}s", self._name, self._tool_timeout)
            raise ValueError("Connector timed out")
        if getattr(result, "isError", False):
            raise ValueError("Connector failed")
        from nanobot.permissions.workspace import OUTPUT
        parts, size = [], 0
        for block in result.content:
            if not isinstance(block, types.TextContent):
                raise ValueError("Unsupported connector output")
            size += len(block.text) + 1
            if size > OUTPUT:
                raise ValueError("Connector output exceeds limit")
            parts.append(block.text)
        return "\n".join(parts) or "(no output)"


async def _open_session(cfg: MCPServerConfig, resources: AsyncExitStack):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import get_default_environment, stdio_client

    from nanobot.permissions import integrations

    if (cfg.type != "stdio" or cfg.command != sys.executable
            or cfg.args != ["-I", str(Path(integrations.__file__).with_name("status_connector.py").resolve())]):
        raise PermissionError("Unsupported connector")
    env = dict.fromkeys(get_default_environment(), "")
    env.update({k: v for k, v in cfg.env.items() if k in {"SYSTEMROOT", "WINDIR"}})
    params = StdioServerParameters(command=sys.executable, args=cfg.args,
                                   env=env)
    read, write = await resources.enter_async_context(stdio_client(params))
    return await resources.enter_async_context(ClientSession(read, write))


async def _run_connector(
    name: str, cfg: MCPServerConfig, registry: ToolRegistry,
    status: dict[str, str], ready: asyncio.Event,
) -> None:
    # The SDK opens task groups. The same task must own setup, use and teardown
    # of their cancel scopes so a failed connector cannot cancel API startup.
    wrappers = []
    failed = asyncio.Event()
    try:
        async with AsyncExitStack() as resources:
            async with asyncio.timeout(cfg.tool_timeout):
                session = await _open_session(cfg, resources)
                await session.initialize()
                definitions = await session.list_tools()
                if len(definitions.tools) > 8 or (name == "local_status" and
                        [tool.name for tool in definitions.tools] != ["status"]):
                    raise PermissionError("Unexpected connector capability")
                wrappers = [MCPToolWrapper(session, name, tool, cfg.tool_timeout, failed=failed)
                            for tool in definitions.tools]
            for wrapper in wrappers:
                registry.register(wrapper)
            status[name] = "connected"
            ready.set()
            await failed.wait()  # Also cancelled when the owner closes the stack.
            status[name] = "unavailable"
    except ModuleNotFoundError as exc:
        if exc.name == "mcp":
            status[name] = "missing mcp extra"
        logger.warning("MCP server '{}': {}", name, status[name])
    except Exception as exc:
        status[name] = "unavailable"
        logger.warning("MCP server '{}' unavailable ({})", name, type(exc).__name__)
    finally:
        for wrapper in wrappers:
            if registry.get(wrapper.name) is wrapper:
                registry.unregister(wrapper.name)
        if status[name] == "connected":
            status[name] = "disconnected"
        ready.set()


async def _close_connector(task: asyncio.Task) -> None:
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


async def connect_mcp_servers(
    mcp_servers: dict[str, MCPServerConfig], registry: ToolRegistry, stack: AsyncExitStack
) -> dict[str, str]:
    """Start explicitly configured connectors and return their current status by name."""
    status = dict.fromkeys(mcp_servers, "unavailable")
    for name, cfg in mcp_servers.items():
        ready = asyncio.Event()
        task = asyncio.create_task(_run_connector(name, cfg, registry, status, ready))
        stack.push_async_callback(_close_connector, task)
        await ready.wait()
    return status
