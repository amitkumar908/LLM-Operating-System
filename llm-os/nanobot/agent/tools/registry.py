"""Tool registry for dynamic tool management."""

from typing import Any

from nanobot.agent.tools.base import Tool, ToolDenied
from nanobot.permissions.policy import Audit, C, Decision


class ToolRegistry:
    """
    Registry for agent tools.

    Allows dynamic registration and execution of tools.
    """

    def __init__(self):
        self.audit = Audit()
        self.connected = False
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool."""
        if type(tool).execute is not Tool.execute:
            raise TypeError("Tools must use the authorized execution method")
        self.unregister(tool.name)
        tool._registry = self
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Unregister a tool by name."""
        tool = self._tools.pop(name, None)
        if tool is not None:
            tool._registry = None

    def get(self, name: str) -> Tool | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def has(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def get_definitions(self) -> list[dict[str, Any]]:
        """Get all tool definitions in OpenAI format."""
        return [tool.to_schema() for tool in self._tools.values()]

    async def execute(self, name: str, params: dict[str, Any]) -> str:
        """Execute a tool by name with given parameters."""
        tool = self._tools.get(name)
        if not tool:
            self.audit.record(C.UNKNOWN, Decision.DENY, "tool", "denied")
            return ToolDenied("Error: Tool unavailable under workspace policy")
        return await Tool._authorized_call(tool, (), params)

    @property
    def tool_names(self) -> list[str]:
        """Get list of registered tool names."""
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools
