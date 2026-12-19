"""Decide whether a failing eval case is an agent, tool or data problem.

  python -m evals.failure_analysis evals/results/rules-v1.json
"""
import json
import sys
from collections import Counter


def label_failure(case, result):
    expected = case["expect"]
    if result["errors"]:
        return "tool"        # a tool call came back with an error
    if expected.get("clarify"):
        return "agent"       # it should have asked for details but went ahead
    wrong = [k for k in ("category", "service", "severity") if not result["checks"][k]]
    if wrong:
        return "agent"       # classification was wrong (so later tool calls may be missing too)
    if result["missing_tools"]:
        return "tool"        # classification fine, but an expected tool was never called
    if not result["checks"]["runbook"]:
        return "data"        # classification fine, but the right runbook was not retrieved
    return "agent"


def main(path):
    results = json.load(open(path))["results"]
    failed = [r for r in results if not r["passed"]]
    print(f"{len(failed)} failing cases")
    for label, count in Counter(r["failure_type"] for r in failed).items():
        print(f"  {label}: {count}")
    for r in failed:
        bad = [k for k, ok in r["checks"].items() if not ok]
        print(f"  {r['id']} [{r['failure_type']}] failed checks: {', '.join(bad)}")


if __name__ == "__main__":
    main(sys.argv[1])
