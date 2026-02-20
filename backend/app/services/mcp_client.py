from __future__ import annotations

import asyncio
import json
import logging
import os
import shlex
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Timeouts in seconds
DISCOVERY_TIMEOUT = 30
TOOL_CALL_TIMEOUT_DEFAULT = 30
TOOL_CALL_TIMEOUT_SLOW = 90  # For heavy servers like puppeteer

# Servers that need extra time
SLOW_SERVERS = {"puppeteer"}

# Only expose these tools to OpenAI per server (keeps token count low).
# Tools NOT listed here can still be called, but won't appear in the API request.
# Use "*" as the only entry to include all tools from that server.
TOOL_WHITELIST: dict[str, set[str]] = {
    "filesystem": {
        "list_directory", "read_file", "write_file",
        "search_files", "directory_tree", "get_file_info",
        "move_file", "create_directory", "edit_file",
    },
    "github": {
        "search_repositories", "get_file_contents", "list_issues",
        "create_issue", "create_or_update_file", "create_repository",
        "list_commits", "search_code", "push_files",
    },
    "puppeteer": {
        "puppeteer_navigate", "puppeteer_screenshot", "puppeteer_click",
        "puppeteer_fill", "puppeteer_evaluate",
    },
    "n8n": {
        "list_workflows", "get_workflow", "create_workflow",
        "update_workflow", "activate_workflow", "deactivate_workflow",
        "run_webhook", "list_executions",
    },
}

# Cache the subprocess env so we don't rebuild it every call
_subprocess_env_cache: dict[str, str] | None = None


def _build_subprocess_env() -> dict[str, str]:
    """Build env dict for MCP subprocesses: os.environ + .env values (cached)."""
    global _subprocess_env_cache
    if _subprocess_env_cache is not None:
        return _subprocess_env_cache

    env = {**os.environ}
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        for k, v in dotenv_values(env_file).items():
            if v is not None:
                env[k] = v
    _subprocess_env_cache = env
    return env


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
            try:
                parts = shlex.split(cmd_str.strip())
            except ValueError:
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
        if not self._configs:
            self._initialized = True
            return []

        all_tools: list[MCPToolProxy] = []

        for cfg in self._configs:
            try:
                logger.info(f"MCP: connecting to '{cfg.name}' ({cfg.command} {cfg.args})")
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
            env=_build_subprocess_env(),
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
            start = time.time()
            server_params = StdioServerParameters(
                command=cfg.command,
                args=cfg.args,
                env=_build_subprocess_env(),
            )

            async with stdio_client(server_params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
                    content_text = ""
                    for block in result.content:
                        if hasattr(block, "text"):
                            content_text += block.text
                    elapsed = time.time() - start
                    logger.info(f"MCP tool {server_name}/{tool_name} completed in {elapsed:.1f}s")
                    return content_text or json.dumps({"result": "empty response"})
        except Exception as e:
            logger.error(f"MCP tool {server_name}/{tool_name} error: {e}")
            return json.dumps({"error": str(e)})

    def get_openai_tool_definitions(self) -> list[dict]:
        """Convert discovered MCP tools to OpenAI function-calling format (filtered by whitelist)."""
        definitions = []
        for tool in self._discovered_tools:
            whitelist = TOOL_WHITELIST.get(tool.server_name)
            if whitelist is not None and "*" not in whitelist and tool.tool_name not in whitelist:
                continue  # Skip non-whitelisted tools (they can still be called)

            definitions.append({
                "type": "function",
                "function": {
                    "name": f"mcp__{tool.server_name}__{tool.tool_name}",
                    "description": f"[MCP:{tool.server_name}] {tool.description}",
                    "parameters": tool.input_schema or {"type": "object", "properties": {}},
                },
            })
        logger.info(f"MCP: exposing {len(definitions)}/{len(self._discovered_tools)} tools to OpenAI")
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
