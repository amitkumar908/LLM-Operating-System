"""Optional bundled MCP child. Accepts no document, path or command arguments."""
from mcp.server.fastmcp import FastMCP

server = FastMCP("local_status")


@server.tool()
def status() -> str:
    """Report local connector readiness."""
    return "ready"


if __name__ == "__main__":
    server.run(transport="stdio")
