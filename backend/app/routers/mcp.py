from fastapi import APIRouter, HTTPException

from app.services.mcp_client import get_mcp_manager

router = APIRouter(tags=["mcp"])


@router.get("/mcp/tools")
async def list_mcp_tools():
    """Discover tools from all configured MCP servers."""
    manager = get_mcp_manager()
    try:
        tools = await manager.discover_tools()
        return {
            "tools": [
                {
                    "server": t.server_name,
                    "name": t.tool_name,
                    "description": t.description,
                }
                for t in tools
            ],
            "total": len(tools),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
