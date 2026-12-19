import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent

SERVERS = {
    "tracker": "mcp_servers.tracker_server",
    "docs": "mcp_servers.docs_server",
    "ci": "mcp_servers.ci_server",
}

TOOLS = {
    "search_issues": "tracker", "get_issue": "tracker", "add_comment": "tracker",
    "search_runbooks": "docs", "get_service_info": "docs",
    "get_build_status": "ci", "fetch_failure_logs": "ci",
}


class MCPToolClient:
    """Starts the three MCP servers over stdio and calls their tools. Keeps a log of every call."""

    def __init__(self):
        self.sessions = {}
        self.calls = []

    async def __aenter__(self):
        self.stack = AsyncExitStack()
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
        for name, module in SERVERS.items():
            params = StdioServerParameters(command=sys.executable, args=["-m", module], env=env, cwd=str(ROOT))
            read, write = await self.stack.enter_async_context(stdio_client(params))
            session = await self.stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self.sessions[name] = session
        return self

    async def __aexit__(self, *exc):
        await self.stack.aclose()

    async def call(self, tool, args):
        self.calls.append(tool)
        try:
            result = await self.sessions[TOOLS[tool]].call_tool(tool, args)
            return json.loads(result.content[0].text)
        except Exception as err:
            return {"ok": False, "error": {"type": "transport", "message": str(err), "retryable": True}}
