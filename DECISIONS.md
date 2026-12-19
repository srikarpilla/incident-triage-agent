# Decisions

## Ontology, RAG index or prompt?

| Fact | Where it lives | Why |
|---|---|---|
| Which team owns a service | ontology | A small, exact fact that must never be guessed. A lookup returns it every time. |
| Which service depends on which | ontology | Needs graph questions ("who depends on auth-service?") that a text search answers badly. |
| Default severity per service | ontology | Used by code to decide severity, so it has to be exact and easy to change in one place. |
| Escalation rule per severity | ontology | Short and rarely changes, attached to the severity itself. |
| Service names and aliases | ontology | Used to recognise a service in free text, so it has to be a clean list. |
| Step by step fix procedures | RAG index (runbooks) | Long text, written by people, changes often. Retrieved by similarity to the symptoms. |
| How past incidents were solved | tracker, searched at run time | Grows every day. Pulled with `search_issues`, not copied anywhere. |
| Output format and the allowed categories | prompt | Stable instructions that tell the model how to answer. |
| Build errors and logs | fetched from the CI tool | Changes with every run, so it is never stored. |

Rule of thumb used: exact facts that code depends on go in the ontology, long text that people maintain goes in
the index, behaviour instructions go in the prompt, and anything that changes per incident is fetched live.

Open question: runbooks mention team names in free text. If a team is renamed, the ontology changes but the
runbooks do not. A check that compares the two would be useful.

## Other choices

- **Keyword classifier as the default model.** Tests and CI need the same answer every run and no API key. The
  agent talks to a small interface (`classify` and `plan`), so `ClaudeLLM` can replace it.
- **MCP SDK pinned below 2.0.** Version 2 renamed `FastMCP`. The code uses the 1.x API.
- **Tools return errors instead of raising.** A failed tool must not crash the graph. The agent decides whether
  to retry or carry on with less context.
- **Retry happens at two levels.** The server retries upstream calls (timeouts, rate limits). The graph retries
  the whole context step when a retryable error still comes back, up to 3 attempts.
- **Human approval before writes.** `add_comment` is only reachable after the approval node.
- **Embedder: character n-gram TF-IDF with recursive chunking.** See `docs/experiment_results.md`. Character
  n-grams handle word forms such as "restarting" and "restart" better than word TF-IDF, and the hashing
  embedder was clearly worst. Switching to it moved the golden set from 49/50 to 50/50. A sentence-transformer
  model can be added with `pip install sentence-transformers` and shows up in the experiment table automatically.
- **Chroma in memory.** The index is small and rebuilt at start-up. A persistent client or pgvector would be the
  next step when the runbook set grows.
- **TF-IDF written with numpy instead of scikit-learn.** The free hosting plan has 512 MB of memory and
  scikit-learn with scipy used about 100 MB of it. The numpy version is about 40 lines and gave the same
  retrieval results on the golden set.
- **Stricter similar-issue matching.** An early version matched past issues on two shared words, so a build
  failure on payment-api pulled up an old token issue just because both mention payment-api. It now ignores
  common words and needs three shared words.
