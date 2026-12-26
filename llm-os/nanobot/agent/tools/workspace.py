"""Construct the common workspace tools with the profile's filesystem boundary."""

from pathlib import Path

from nanobot.agent.tools.filesystem import EditFileTool, ListDirTool, ReadFileTool, WriteFileTool
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.agent.tools.shell import ExecTool
from nanobot.agent.tools.web import WebFetchTool, WebSearchTool
from nanobot.config.schema import ExecToolConfig


def workspace_tools(root: Path, *, boundary=None, restricted: bool, read_only: bool,
                    execution: ExecToolConfig, search_key: str | None, proxy: str | None) -> ToolRegistry:
    tools = ToolRegistry()
    allowed = root if restricted or read_only else None
    for cls in (ReadFileTool, ListDirTool):
        tools.register(cls(workspace=root, allowed_dir=allowed, boundary=boundary))
    if not read_only:
        for cls in (WriteFileTool, EditFileTool):
            tools.register(cls(workspace=root, allowed_dir=allowed))
        tools.register(ExecTool(working_dir=str(root), timeout=execution.timeout,
                                restrict_to_workspace=restricted, path_append=execution.path_append))
        tools.register(WebSearchTool(api_key=search_key, proxy=proxy))
        tools.register(WebFetchTool(proxy=proxy))
    return tools
