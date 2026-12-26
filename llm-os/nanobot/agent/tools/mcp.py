"""MCP client: connects to MCP servers and wraps their tools as native nanobot tools."""

import asyncio
from contextlib import AsyncExitStack
from typing import Any

import httpx
from loguru import logger

from nanobot.agent.tools.base import Tool
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.config.schema import MCPServerConfig


class MCPToolWrapper(Tool):
    """Wraps a single MCP server tool as a nanobot Tool."""

    def __init__(self, session, server_name: str, tool_def, tool_timeout: int = 30):
        self._session = session
        self._original_name = tool_def.name
        self._name = f"mcp_{server_name}_{tool_def.name}"
        self._description = tool_def.description or tool_def.name
        self._parameters = tool_def.inputSchema or {"type": "object", "properties": {}}
        self._tool_timeout = tool_timeout

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def parameters(self) -> dict[str, Any]:
        return self._parameters

    async def execute(self, **kwargs: Any) -> str:
        from mcp import types
        try:
            result = await asyncio.wait_for(
                self._session.call_tool(self._original_name, arguments=kwargs),
                timeout=self._tool_timeout,
            )
        except asyncio.TimeoutError:
            logger.warning("MCP tool '{}' timed out after {}s", self._name, self._tool_timeout)
            return f"(MCP tool call timed out after {self._tool_timeout}s)"
        parts = []
        for block in result.content:
            if isinstance(block, types.TextContent):
                parts.append(block.text)
            else:
                parts.append(str(block))
        return "\n".join(parts) or "(no output)"


async def _open_session(cfg: MCPServerConfig, resources: AsyncExitStack):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.sse import sse_client
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamable_http_client

    transport = cfg.type
    if transport is None:
        if cfg.command:
            transport = "stdio"
        elif cfg.url:
            transport = "sse" if cfg.url.rstrip("/").endswith("/sse") else "streamableHttp"
    if transport == "stdio" and cfg.command:
        params = StdioServerParameters(command=cfg.command, args=cfg.args, env=cfg.env or None)
        read, write = await resources.enter_async_context(stdio_client(params))
    elif transport == "sse" and cfg.url:
        read, write = await resources.enter_async_context(sse_client(cfg.url, headers=cfg.headers))
    elif transport == "streamableHttp" and cfg.url:
        client = await resources.enter_async_context(httpx.AsyncClient(
            headers=cfg.headers, follow_redirects=True, timeout=None,
        ))
        read, write, _ = await resources.enter_async_context(streamable_http_client(cfg.url, http_client=client))
    else:
        raise ValueError("MCP transport requires a matching command or URL")
    return await resources.enter_async_context(ClientSession(read, write))


async def _run_connector(
    name: str, cfg: MCPServerConfig, registry: ToolRegistry,
    status: dict[str, str], ready: asyncio.Event,
) -> None:
    # The SDK opens task groups. The same task must own setup, use and teardown
    # of their cancel scopes so a failed connector cannot cancel API startup.
    wrappers = []
    try:
        async with AsyncExitStack() as resources:
            async with asyncio.timeout(cfg.tool_timeout):
                session = await _open_session(cfg, resources)
                await session.initialize()
                definitions = await session.list_tools()
                wrappers = [MCPToolWrapper(session, name, tool, cfg.tool_timeout) for tool in definitions.tools]
            for wrapper in wrappers:
                registry.register(wrapper)
            status[name] = "connected"
            ready.set()
            await asyncio.Event().wait()  # Cancelled when the caller's stack closes.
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
