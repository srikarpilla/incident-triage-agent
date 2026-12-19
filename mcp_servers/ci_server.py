"""MCP server that exposes build status and failure logs."""
import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mcp_servers.common import NotFound, run_tool

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("CI_DATA_DIR", ROOT / "data"))
mcp = FastMCP("ci", log_level="WARNING")


def load_builds():
    return json.loads((DATA / "builds.json").read_text())


def find_build(build_id):
    builds = load_builds()
    if build_id not in builds:
        raise NotFound(f"build {build_id} not found")
    return builds[build_id]


@mcp.tool()
def get_build_status(build_id: str) -> dict:
    """Get the status, branch and commit of a CI build."""
    return run_tool(lambda: {"build_id": build_id, **find_build(build_id)})


@mcp.tool()
def fetch_failure_logs(build_id: str, max_lines: int = 40) -> dict:
    """Get the last lines of the log of a build."""
    def read_log():
        find_build(build_id)
        path = DATA / "logs" / f"{build_id}.log"
        if not path.exists():
            raise NotFound(f"no log file for {build_id}")
        lines = path.read_text().splitlines()[-max_lines:]
        return {"build_id": build_id, "lines": lines}
    return run_tool(read_log)


if __name__ == "__main__":
    mcp.run()
