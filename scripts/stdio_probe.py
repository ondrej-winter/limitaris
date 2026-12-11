"""Disposable no-data launch probe; never installed as a Limitaris operation."""

from mcp.server import MCPServer

server = MCPServer("limitaris-launch-probe")


@server.tool()
def launch_probe() -> dict[str, str]:
    """Return a synthetic constant to verify transport."""
    return {"probe": "limitaris-stdio-ok"}


if __name__ == "__main__":
    server.run(transport="stdio")
