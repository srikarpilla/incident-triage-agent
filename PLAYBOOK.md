# Playbook

Things that came up while building this, in case they help on the next agent.

1. **Return errors as data.** Every MCP tool returns `ok`, `data` or `error` with a `retryable` flag. The agent
   code stays short because it never needs try/except around a tool call.
2. **Retry only what can succeed.** Timeouts and rate limits are retried. Bad tokens and missing items are not.
3. **Pause before writing.** LangGraph `interrupt` plus a checkpoint database gives a real approval step, and the
   run can continue in another process.
4. **Test the graph with a fake tool client.** The same `call(tool, args)` interface is used by the real MCP client
   and by a fake one, so the retry and fallback paths are easy to test.
5. **Label failures by cause.** Putting each failing eval into agent, tool or data pointed at the fix quickly. Check
   the classification first, because a wrong classification also causes missing tool calls.
6. **Look at the data before the model.** Two failing cases were fixed by rewriting a runbook and changing the
   embedder, not by touching the classifier.
7. **A bad version should show up as a regression.** The `rules-v2` run exists to prove that the baseline
   comparison catches a changed model.
8. **Keep one source of truth for exact facts.** Ownership, severity and dependencies live only in the ontology.
