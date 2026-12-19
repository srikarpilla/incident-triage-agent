MIN_CONFIDENCE = 0.5
MAX_ATTEMPTS = 3


class TriageNodes:
    def __init__(self, tools, llm, aliases, default_severities):
        self.tools = tools
        self.llm = llm
        self.aliases = aliases
        self.default_severities = default_severities

    async def classify(self, state):
        inc = state["incident"]
        result = self.llm.classify(inc["title"], inc.get("body", ""), self.aliases, self.default_severities)
        return {"category": result["category"], "service": result.get("service"),
                "severity": result["severity"], "confidence": result["confidence"],
                "attempts": 0, "errors": [], "trace": [], "context": {}}

    def after_classify(self, state):
        if state["confidence"] < MIN_CONFIDENCE:
            return "ask_for_details"
        return "retrieve_context"

    async def ask_for_details(self, state):
        text = ("I could not tell what kind of incident this is. Please add the affected service, "
                "the exact error message and when it started.")
        return {"summary": text}

    async def retrieve_context(self, state):
        inc = state["incident"]
        query = f"{state['category'].replace('_', ' ')} {inc['title']} {inc.get('body', '')}"
        context, errors = {}, []
        trace = list(state.get("trace", []))

        async def call(tool, args):
            result = await self.tools.call(tool, args)
            trace.append({"tool": tool, "ok": result["ok"]})
            if not result["ok"]:
                errors.append({"tool": tool, **result["error"]})
                return None
            return result["data"]

        context["runbooks"] = await call("search_runbooks", {"query": query, "top_k": 3})
        if state.get("service"):
            context["service_info"] = await call("get_service_info", {"service": state["service"]})

        similar = await call("search_issues", {"query": query, "limit": 3})
        if similar:
            context["similar_issue"] = await call("get_issue", {"issue_id": similar[0]["id"]})

        if inc.get("build_id"):
            context["build"] = await call("get_build_status", {"build_id": inc["build_id"]})
            if context["build"] and context["build"]["status"] == "failed":
                logs = await call("fetch_failure_logs", {"build_id": inc["build_id"]})
                context["logs"] = logs["lines"] if logs else []

        return {"context": context, "errors": errors, "trace": trace, "attempts": state.get("attempts", 0) + 1}

    def after_retrieve(self, state):
        can_retry = any(e["retryable"] for e in state["errors"])
        if can_retry and state["attempts"] < MAX_ATTEMPTS:
            return "retrieve_context"
        return "plan"

    async def plan(self, state):
        plan = self.llm.plan(state)
        lines = [f"**Triage: {state['category']} on {state.get('service') or 'unknown service'} ({state['severity']})**", ""]
        lines.append(plan["analysis"])
        lines.append("")
        lines.append("Suggested steps:")
        lines += [f"{i}. {step}" for i, step in enumerate(plan["steps"], 1)]
        if state["errors"]:
            failed = ", ".join(sorted({e["tool"] for e in state["errors"]}))
            lines += ["", f"Note: some context was not available ({failed})."]
        return {"steps": plan["steps"], "draft_comment": "\n".join(lines)}

    async def human_approval(self, state):
        from langgraph.types import interrupt
        if state.get("auto_approve"):
            return {"approved": True}
        answer = interrupt({"draft_comment": state["draft_comment"]})
        return {"approved": bool(answer)}

    def after_approval(self, state):
        return "execute" if state["approved"] else "summarize"

    async def execute(self, state):
        result = await self.tools.call("add_comment", {"issue_id": state["incident"]["id"],
                                                       "body": state["draft_comment"]})
        trace = state["trace"] + [{"tool": "add_comment", "ok": result["ok"]}]
        if result["ok"]:
            return {"comment_posted": True, "trace": trace}
        return {"comment_posted": False, "trace": trace,
                "errors": state["errors"] + [{"tool": "add_comment", **result["error"]}]}

    async def summarize(self, state):
        inc = state["incident"]
        text = f"{inc['id']}: {state['category']} on {state.get('service')} ({state['severity']}). "
        if state.get("comment_posted"):
            text += "Triage comment posted."
        elif state.get("approved") is False:
            text += "Plan was rejected, nothing was written."
        else:
            text += "Comment could not be posted."
        return {"summary": text}
