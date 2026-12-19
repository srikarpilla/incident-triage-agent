"""Small web API and demo page for the triage agent.

  uvicorn web.main:app --reload
"""
import json
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from pydantic import BaseModel, Field

from agent.graph import build_graph
from agent.llm import get_llm
from agent.mcp_client import MCPToolClient

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"

EXAMPLE_IDS = ["G-10", "G-01", "G-22", "G-27", "G-36", "G-47"]


class TriageRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(default="", max_length=2000)
    build_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9-]{1,20}$")


class ApprovalRequest(BaseModel):
    thread_id: str = Field(pattern=r"^[a-f0-9]{8}$")
    approve: bool


@asynccontextmanager
async def lifespan(app):
    async with MCPToolClient() as tools:
        app.state.llm = get_llm()
        app.state.graph = build_graph(tools, app.state.llm, MemorySaver())
        yield


app = FastAPI(title="Incident Triage Agent", lifespan=lifespan)


def config_for(thread_id):
    return {"configurable": {"thread_id": thread_id}}


async def view_of(graph, thread_id):
    """Turn the saved graph state into the JSON the page needs."""
    snapshot = await graph.aget_state(config_for(thread_id))
    state = snapshot.values
    context = state.get("context") or {}

    if snapshot.next:
        status = "awaiting_approval"
    elif not state.get("draft_comment"):
        status = "needs_details"
    else:
        status = "done"

    similar = context.get("similar_issue")
    return {
        "thread_id": thread_id,
        "status": status,
        "incident_id": state["incident"]["id"],
        "category": state.get("category"),
        "service": state.get("service"),
        "severity": state.get("severity"),
        "confidence": state.get("confidence"),
        "runbooks": [{"title": r["title"], "source": r["source"], "score": r["score"]}
                     for r in context.get("runbooks") or []],
        "service_info": context.get("service_info"),
        "similar_issue": {"id": similar["id"], "title": similar["title"]} if similar else None,
        "build": context.get("build"),
        "trace": state.get("trace", []),
        "errors": state.get("errors", []),
        "steps": state.get("steps", []),
        "draft_comment": state.get("draft_comment"),
        "comment_posted": state.get("comment_posted"),
        "approved": state.get("approved"),
        "summary": state.get("summary"),
    }


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/about")
async def about():
    baseline = json.load(open(ROOT / "evals" / "baseline.json"))
    return {"model": app.state.llm.version, "golden_cases": len(baseline["cases"]),
            "golden_passing": sum(baseline["cases"].values()), "baseline_model": baseline["model"]}


@app.get("/api/examples")
async def examples():
    cases = json.load(open(ROOT / "evals" / "golden.json"))
    picked = [c for c in cases if c["id"] in EXAMPLE_IDS]
    return [{"title": c["title"], "body": c["body"], "build_id": c.get("build_id")} for c in picked]


@app.post("/api/triage")
async def triage(req: TriageRequest):
    thread_id = uuid.uuid4().hex[:8]
    incident = {"id": f"WEB-{thread_id}", "title": req.title.strip(), "body": req.body.strip()}
    if req.build_id:
        incident["build_id"] = req.build_id
    try:
        await app.state.graph.ainvoke({"incident": incident}, config_for(thread_id))
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"the agent failed: {err}")
    return await view_of(app.state.graph, thread_id)


@app.post("/api/approve")
async def approve(req: ApprovalRequest):
    graph = app.state.graph
    snapshot = await graph.aget_state(config_for(req.thread_id))
    if not snapshot.next:
        raise HTTPException(status_code=409, detail="this run is not waiting for approval")
    await graph.ainvoke(Command(resume=req.approve), config_for(req.thread_id))
    return await view_of(graph, req.thread_id)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
