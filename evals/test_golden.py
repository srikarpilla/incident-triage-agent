"""Pytest wrapper around the eval run, so CI fails on regressions."""
import json

from evals.run_eval import HERE, evaluate, find_regressions


def test_no_regressions_against_baseline():
    results = evaluate("rules-v1")
    baseline = json.load(open(HERE / "baseline.json"))
    assert find_regressions(results, baseline) == []


def test_pass_rate_stays_high():
    results = evaluate("rules-v1")
    assert sum(r["passed"] for r in results) / len(results) >= 0.9
