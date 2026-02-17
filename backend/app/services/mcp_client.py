from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class MCPServerConfig:
    name: str
    command: str
    args: list[str] = field(default_factory=list)


@dataclass
class MCPToolProxy:
    """Represents a tool exposed by an external MCP server."""
    server_name: str
    tool_name: str
    description: str
    input_schema: dict


class MCPClientManager:
    """
    Manages connections to external MCP servers.

    Parses MCP_SERVERS from .env (format: "name:command arg1 arg2,name2:command2")
    and can discover tools from those servers.
    """

    def __init__(self) -> None:
        self._configs: list[MCPServerConfig] = []
        self._discovered_tools: list[MCPToolProxy] = []
        self._initialized = False

    def load_configs(self) -> None:
        settings = get_settings()
        raw = settings.mcp_servers.strip()
        if not raw:
            self._configs = []
            return

        configs = []
        for entry in raw.split(","):
            entry = entry.strip()
            if ":" not in entry:
                continue
            name, cmd_str = entry.split(":", 1)
            parts = cmd_str.strip().split()
            if not parts:
                continue
            configs.append(MCPServerConfig(
                name=name.strip(),
                command=parts[0],
                args=parts[1:],
            ))
        self._configs = configs

    async def discover_tools(self) -> list[MCPToolProxy]:
        """Connect to each configured MCP server and discover available tools."""
        if self._initialized:
            return self._discovered_tools

        self.load_configs()
        all_tools: list[MCPToolProxy] = []

        for cfg in self._configs:
            try:
                tools = await self._discover_from_server(cfg)
                all_tools.extend(tools)
                logger.info(f"MCP server '{cfg.name}': discovered {len(tools)} tools")
            except Exception as e:
                logger.warning(f"MCP server '{cfg.name}' discovery failed: {e}")

        self._discovered_tools = all_tools
        self._initialized = True
        return all_tools

    async def _discover_from_server(self, cfg: MCPServerConfig) -> list[MCPToolProxy]:
        server_params = StdioServerParameters(
            command=cfg.command,
            args=cfg.args,
        )

        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.list_tools()

                return [
                    MCPToolProxy(
                        server_name=cfg.name,
                        tool_name=t.name,
                        description=t.description or "",
                        input_schema=t.inputSchema if hasattr(t, "inputSchema") else {},
                    )
                    for t in result.tools
                ]

    async def call_tool(self, server_name: str, tool_name: str, arguments: dict) -> str:
        """Call a tool on a specific MCP server and return the result as a string."""
        cfg = next((c for c in self._configs if c.name == server_name), None)
        if cfg is None:
            return json.dumps({"error": f"MCP server '{server_name}' not configured"})

        try:
            server_params = StdioServerParameters(
                command=cfg.command,
                args=cfg.args,
            )

            async with stdio_client(server_params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
                    content_text = ""
                    for block in result.content:
                        if hasattr(block, "text"):
                            content_text += block.text
                    return content_text or json.dumps({"result": "empty response"})
        except Exception as e:
            return json.dumps({"error": str(e)})

    def get_openai_tool_definitions(self) -> list[dict]:
        """Convert discovered MCP tools to OpenAI function-calling format."""
        definitions = []
        for tool in self._discovered_tools:
            definitions.append({
                "type": "function",
                "function": {
                    "name": f"mcp__{tool.server_name}__{tool.tool_name}",
                    "description": f"[MCP:{tool.server_name}] {tool.description}",
                    "parameters": tool.input_schema or {"type": "object", "properties": {}},
                },
            })
        return definitions

    def parse_mcp_tool_call(self, function_name: str) -> tuple[str, str] | None:
        """Parse 'mcp__server__tool' back to (server_name, tool_name). Returns None if not MCP."""
        if not function_name.startswith("mcp__"):
            return None
        parts = function_name.split("__", 2)
        if len(parts) != 3:
            return None
        return parts[1], parts[2]


# Singleton
_manager: MCPClientManager | None = None


def get_mcp_manager() -> MCPClientManager:
    global _manager
    if _manager is None:
        _manager = MCPClientManager()
    return _manager
