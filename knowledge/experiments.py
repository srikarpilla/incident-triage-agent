"""Compare chunking strategies and embedders on the golden incidents.

  python -m knowledge.experiments

Each incident is a query, and the expected runbook is the right answer.
Writes the table to docs/experiment_results.md.
"""
import json
from pathlib import Path

from knowledge.chunking import CHUNKERS
from knowledge.embedders import available_embedders
from knowledge.store import RunbookStore

ROOT = Path(__file__).resolve().parent.parent


def evaluate(chunker, embedder, cases, chunk_size=400):
    store = RunbookStore(chunker=chunker, embedder=embedder, chunk_size=chunk_size)
    hit1 = hit3 = 0
    reciprocal = 0.0
    for case in cases:
        results = store.search(f"{case['title']} {case['body']}", top_k=3)
        sources = [r["source"] for r in results]
        expected = case["expect"]["runbook"]
        hit1 += sources[:1] == [expected]
        hit3 += expected in sources
        if expected in sources:
            reciprocal += 1 / (sources.index(expected) + 1)
    n = len(cases)
    return {"chunks": len(store.texts), "hit@1": hit1 / n, "hit@3": hit3 / n, "mrr": reciprocal / n}


def main():
    cases = [c for c in json.load(open(ROOT / "evals" / "golden.json")) if not c["expect"].get("clarify")]
    lines = ["| chunker | embedder | chunks | hit@1 | hit@3 | MRR |", "|---|---|---|---|---|---|"]
    for chunker in CHUNKERS:
        for embedder in available_embedders():
            r = evaluate(chunker, embedder, cases)
            lines.append(f"| {chunker} | {embedder} | {r['chunks']} | {r['hit@1']:.2f} | {r['hit@3']:.2f} | {r['mrr']:.2f} |")
            print(lines[-1])

    out = ROOT / "docs" / "experiment_results.md"
    out.write_text(f"# Chunking and embedding comparison\n\n{len(cases)} golden incidents, chunk size 400 characters.\n\n"
                   + "\n".join(lines) + "\n")
    print("saved", out)


if __name__ == "__main__":
    main()
