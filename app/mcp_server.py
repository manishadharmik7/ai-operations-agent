"""MCP server: exposes the helpdesk tools to any MCP client (Inspector, Claude Desktop, ...).

Run: uv run python -m app.mcp_server     (stdio transport)
"""
from mcp.server.mcpserver import MCPServer      # line 5  (was: from mcp.server.fastmcp import FastMCP)
from app.tools import get_leave_balance, get_ticket_status, search_runbooks

mcp = MCPServer("helpdesk")

for fn in (get_leave_balance, get_ticket_status, search_runbooks):
    mcp.tool()(fn)


if __name__ == '__main__':
    mcp.run()
