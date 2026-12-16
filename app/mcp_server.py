"""MCP server: exposes the helpdesk tools to any MCP client (Inspector, Claude Desktop, ...).

Run: uv run python -m app.mcp_server     (stdio transport)
"""
import os
from mcp.server.mcpserver import MCPServer      
from app.tools import get_leave_balance, get_ticket_status, search_runbooks

EMPLOYEE_ID = os.environ.get("EMPLOYEE_ID")
if not EMPLOYEE_ID:
    raise SystemExit("Set EMPLOYEE_ID, for example EMPLOYEE_ID=E101")

mcp = MCPServer("helpdesk")

mcp.tool()(search_runbooks)

@mcp.tool()
def get_my_leave_balance() -> dict:
    """Get the remaining annual and sick leave days of the logged-in employee."""
    return get_leave_balance(employee_id=EMPLOYEE_ID)

@mcp.tool()
def get_my_ticket_status(ticket_id: int) -> dict:
    """Get the status of one of the logged-in employee's tickets.

    Args:
        ticket_id: The ticket ID number, for example 1.
    """
    result = get_ticket_status(ticket_id=ticket_id)
    if "error" in result:          
        return result
    if result['employee_id'] != EMPLOYEE_ID:
        return {"error": "You can only see your own tickets."}
    return result

if __name__ == '__main__':
    mcp.run()
