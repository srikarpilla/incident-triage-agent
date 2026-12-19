"""Run the golden dataset through the agent and compare with the saved baseline.

  python -m evals.run_eval                          run with rules-v1 and compare to the baseline
  python -m evals.run_eval --model rules-v2         try another model version
  python -m evals.run_eval --update-baseline        save this run as the new baseline

Exit code is 1 when a case that passed in the baseline now fails.
"""
import argparse
import asyncio
import json
import os
import tempfile
from pathlib import Path

from agent.graph import build_graph
from agent.llm import get_llm
from agent.mcp_client import MCPToolClient
from evals.failure_analysis import label_failure

HERE = Path(__file__).resolve().parent
BASE_TOOLS = ["search_runbooks", "get_service_info", "search_issues", "add_comment"]


def score_case(case, state, calls):
    expected = case["expect"]
    context = state.get("context") or {}
    retrieved = [r["source"] for r in context.get("runbooks") or []]
    missing = []

    if expected.get("clarify"):
        checks = {"asked_for_details": not calls}
    else:
        required = BASE_TOOLS + (["get_build_status", "fetch_failure_logs"] if case.get("build_id") else [])
        missing = [t for t in required if t not in calls]
        checks = {
            "category": state.get("category") == expected["category"],
            "service": state.get("service") == expected["service"],
            "severity": state.get("severity") == expected["severity"],
            "runbook": expected["runbook"] in retrieved,
            "tools": not missing,
            "comment": state.get("comment_posted") is True,
        }

    return {
        "id": case["id"],
        "passed": all(checks.values()),
        "checks": checks,
        "got": {k: state.get(k) for k in ("category", "service", "severity")},
        "retrieved": retrieved,
        "errors": state.get("errors") or [],
        "missing_tools": missing,
    }


async def run_all(cases, model):
    results = []
    async with MCPToolClient() as tools:
        graph = build_graph(tools, get_llm(model=model))
        for case in cases:
            tools.calls.clear()
            incident = {"id": case["id"], "title": case["title"], "body": case["body"]}
            if case.get("build_id"):
                incident["build_id"] = case["build_id"]
            config = {"configurable": {"thread_id": case["id"]}}
            state = await graph.ainvoke({"incident": incident, "auto_approve": True}, config)
            result = score_case(case, state, list(tools.calls))
            if not result["passed"]:
                result["failure_type"] = label_failure(case, result)
            results.append(result)
    return results


def find_regressions(results, baseline):
    now = {r["id"]: r["passed"] for r in results}
    return [cid for cid, was_ok in baseline["cases"].items() if was_ok and not now.get(cid, False)]


def evaluate(model, golden_file=HERE / "golden.json"):
    os.environ["TRACKER_COMMENTS_FILE"] = os.path.join(tempfile.mkdtemp(), "comments.json")
    cases = json.load(open(golden_file))
    return asyncio.run(run_all(cases, model))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=os.getenv("LLM_MODEL", "rules-v1"))
    parser.add_argument("--baseline", default=str(HERE / "baseline.json"))
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()

    results = evaluate(args.model)
    passed = sum(r["passed"] for r in results)
    print(f"model: {args.model}")
    print(f"passed {passed}/{len(results)} ({passed / len(results):.0%})")

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    with open(out_dir / f"{args.model}.json", "w") as f:
        json.dump({"model": args.model, "results": results}, f, indent=2)

    failed = [r for r in results if not r["passed"]]
    for r in failed:
        bad = ", ".join(k for k, ok in r["checks"].items() if not ok)
        print(f"  FAIL {r['id']} [{r['failure_type']}] {bad}")

    if args.update_baseline:
        baseline = {"model": args.model, "pass_rate": round(passed / len(results), 3),
                    "cases": {r["id"]: r["passed"] for r in results}}
        json.dump(baseline, open(args.baseline, "w"), indent=2)
        print(f"baseline saved to {args.baseline}")
        return 0

    if not os.path.exists(args.baseline):
        print("no baseline yet, run with --update-baseline")
        return 0

    baseline = json.load(open(args.baseline))
    regressions = find_regressions(results, baseline)
    print(f"baseline: {baseline['model']} ({baseline['pass_rate']:.0%})")
    if regressions:
        print("REGRESSIONS:", ", ".join(regressions))
        return 1
    print("no regressions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
