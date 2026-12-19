"""Starts the real MCP servers over stdio and calls every tool once."""
import asyncio
import os

from agent.mcp_client import MCPToolClient


def test_every_tool_works_over_mcp(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACKER_COMMENTS_FILE", str(tmp_path / "comments.json"))

    async def run():
        async with MCPToolClient() as tools:
            out = {}
            out["runbooks"] = await tools.call("search_runbooks", {"query": "database connection pool exhausted"})
            out["service"] = await tools.call("get_service_info", {"service": "order-service"})
            out["search"] = await tools.call("search_issues", {"query": "payment-api returning 503 after deploy"})
            out["issue"] = await tools.call("get_issue", {"issue_id": "ISS-1001"})
            out["missing"] = await tools.call("get_issue", {"issue_id": "nope"})
            out["comment"] = await tools.call("add_comment", {"issue_id": "ISS-1001", "body": "test"})
            out["build"] = await tools.call("get_build_status", {"build_id": "b-2001"})
            out["logs"] = await tools.call("fetch_failure_logs", {"build_id": "b-2001"})
            return out

    out = asyncio.run(run())
    assert out["runbooks"]["data"][0]["source"] == "db-connection-pool.md"
    assert out["service"]["data"]["team"] == "commerce-team"
    assert out["search"]["data"][0]["id"] == "ISS-1001"
    assert out["issue"]["ok"]
    assert out["missing"]["error"]["type"] == "not_found"
    assert out["comment"]["data"]["comment_count"] == 1
    assert out["build"]["data"]["status"] == "failed"
    assert any("TypeError" in line for line in out["logs"]["data"]["lines"])
    assert os.path.exists(tmp_path / "comments.json")
