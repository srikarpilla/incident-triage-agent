"""Run the triage agent on one incident.

  python -m agent.cli --title "payment-api returns 503" --body "pods keep restarting"
  python -m agent.cli --file data/sample_incident.json
  python -m agent.cli --resume INC-900        (continue a run that was waiting for approval)
"""
import argparse
import asyncio
import json
import os

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command

from agent.graph import build_graph
from agent.llm import get_llm
from agent.mcp_client import MCPToolClient


def ask_yes_no(question):
    """Returns True/False, or None if there is no one to answer (the run stays paused)."""
    try:
        return input(question + " [y/N] ").strip().lower() == "y"
    except EOFError:
        return None


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file")
    parser.add_argument("--id", default="INC-900")
    parser.add_argument("--title")
    parser.add_argument("--body", default="")
    parser.add_argument("--build-id")
    parser.add_argument("--model", help="rules-v1, rules-v2 or a Claude model name")
    parser.add_argument("--backend", help="rules or claude")
    parser.add_argument("--yes", action="store_true", help="approve without asking")
    parser.add_argument("--resume", metavar="INCIDENT_ID")
    parser.add_argument("--db", default="data/out/checkpoints.db")
    args = parser.parse_args()

    if args.file:
        incident = json.load(open(args.file))
    else:
        incident = {"id": args.id, "title": args.title, "body": args.body}
        if args.build_id:
            incident["build_id"] = args.build_id

    os.makedirs(os.path.dirname(args.db), exist_ok=True)

    async with MCPToolClient() as tools, AsyncSqliteSaver.from_conn_string(args.db) as saver:
        graph = build_graph(tools, get_llm(args.backend, args.model), saver)
        thread_id = args.resume or incident["id"]
        config = {"configurable": {"thread_id": thread_id}}

        if not args.resume:
            await graph.ainvoke({"incident": incident, "auto_approve": args.yes}, config)

        snapshot = await graph.aget_state(config)
        if snapshot.next:  # stopped at the approval step
            print("\n--- Draft comment ---")
            print(snapshot.values["draft_comment"])
            print("---------------------\n")
            answer = ask_yes_no("Post this comment to the tracker?")
            if answer is None:
                print(f"\nPaused. Continue later with: python -m agent.cli --resume {thread_id}")
                return
            await graph.ainvoke(Command(resume=answer), config)

        final = (await graph.aget_state(config)).values
        print(final["summary"])
        print("tool calls:", ", ".join(tools.calls))


if __name__ == "__main__":
    asyncio.run(main())
