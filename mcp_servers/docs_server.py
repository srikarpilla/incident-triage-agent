"""MCP server for the knowledge layer: runbook search (RAG) and service lookups (ontology)."""
from mcp.server.fastmcp import FastMCP

from knowledge.ontology import load_ontology, service_info
from knowledge.store import RunbookStore
from mcp_servers.common import NotFound, run_tool

mcp = FastMCP("docs", log_level="WARNING")
_store = None
_graph = None


def get_store():
    global _store
    if _store is None:
        _store = RunbookStore()
    return _store


def get_graph():
    global _graph
    if _graph is None:
        _graph = load_ontology()
    return _graph


@mcp.tool()
def search_runbooks(query: str, top_k: int = 3) -> dict:
    """Search the runbook index. Returns the best matching runbooks with their steps."""
    return run_tool(lambda: get_store().search(query, top_k))


@mcp.tool()
def get_service_info(service: str) -> dict:
    """Look up a service in the ontology: owning team, default severity, dependencies and dependents."""
    def lookup():
        info = service_info(get_graph(), service)
        if info is None:
            raise NotFound(f"service {service} is not in the ontology")
        return info
    return run_tool(lookup)


if __name__ == "__main__":
    mcp.run()
