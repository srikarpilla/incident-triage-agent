import asyncio

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from agent.graph import build_graph
from agent.llm import RuleLLM

OUTAGE = {"id": "T-1", "title": "payment-api is down", "body": "Users get 503 after the release."}
VAGUE = {"id": "T-2", "title": "Something is wrong", "body": "Please look."}


class FakeTools:
    """Stands in for the MCP client. `broken` maps a tool name to how many calls should fail."""

    def __init__(self, broken=None, retryable=True):
        self.calls = []
        self.broken = dict(broken or {})
        self.retryable = retryable
        self.comments = []

    async def call(self, tool, args):
        self.calls.append(tool)
        if self.broken.get(tool, 0) > 0:
            self.broken[tool] -= 1
            return {"ok": False, "error": {"type": "timeout", "message": "slow", "retryable": self.retryable}}
        if tool == "search_runbooks":
            return {"ok": True, "data": [{"source": "service-outage.md", "title": "Service outage", "score": 0.5,
                                          "snippet": "", "steps": ["Check the pods", "Roll back the release"]}]}
        if tool == "get_service_info":
            return {"ok": True, "data": {"service": "payment-api", "team": "payments-team", "default_severity": "sev1",
                                         "escalation": "page the on-call engineer now",
                                         "depends_on": ["auth-service"], "dependents": []}}
        if tool == "search_issues":
            return {"ok": True, "data": []}
        if tool == "add_comment":
            self.comments.append(args["body"])
            return {"ok": True, "data": {}}
        return {"ok": False, "error": {"type": "not_found", "message": tool, "retryable": False}}


def make_graph(tools):
    return build_graph(tools, RuleLLM(), MemorySaver())


def config(name):
    return {"configurable": {"thread_id": name}}


def test_approved_run_posts_comment():
    tools = FakeTools()
    graph = make_graph(tools)

    async def run():
        await graph.ainvoke({"incident": OUTAGE}, config("a"))
        paused = await graph.aget_state(config("a"))
        assert paused.next == ("human_approval",)
        assert tools.comments == []          # nothing written before approval
        return await graph.ainvoke(Command(resume=True), config("a"))

    final = asyncio.run(run())
    assert final["comment_posted"] is True
    assert len(tools.comments) == 1
    assert "Roll back the release" in tools.comments[0]


def test_rejected_run_writes_nothing():
    tools = FakeTools()
    graph = make_graph(tools)

    async def run():
        await graph.ainvoke({"incident": OUTAGE}, config("b"))
        return await graph.ainvoke(Command(resume=False), config("b"))

    final = asyncio.run(run())
    assert tools.comments == []
    assert "rejected" in final["summary"]


def test_vague_incident_asks_for_details_and_calls_no_tools():
    tools = FakeTools()
    final = asyncio.run(make_graph(tools).ainvoke({"incident": VAGUE}, config("c")))
    assert tools.calls == []
    assert "add the affected service" in final["summary"]


def test_transient_failure_is_retried():
    tools = FakeTools(broken={"search_runbooks": 1})
    final = asyncio.run(make_graph(tools).ainvoke({"incident": OUTAGE, "auto_approve": True}, config("d")))
    assert tools.calls.count("search_runbooks") == 2
    assert final["errors"] == []
    assert final["comment_posted"] is True


def test_permanent_failure_falls_back_to_a_degraded_plan():
    tools = FakeTools(broken={"search_runbooks": 99})
    final = asyncio.run(make_graph(tools).ainvoke({"incident": OUTAGE, "auto_approve": True}, config("e")))
    assert tools.calls.count("search_runbooks") == 3          # gave up after MAX_ATTEMPTS
    assert "some context was not available" in final["draft_comment"]
    assert final["comment_posted"] is True


def test_non_retryable_failure_is_not_retried():
    tools = FakeTools(broken={"get_service_info": 99}, retryable=False)
    asyncio.run(make_graph(tools).ainvoke({"incident": OUTAGE, "auto_approve": True}, config("f")))
    assert tools.calls.count("get_service_info") == 1
