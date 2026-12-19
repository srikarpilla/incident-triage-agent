import json
import os
import re

from knowledge.ontology import match_service

CATEGORIES = ["build_failure", "outage", "performance", "auth_issue", "data_issue", "config_error"]

KEYWORDS = {
    "build_failure": ["build", "ci pipeline", "compile", "ci run", "lockfile", "test failed", "tests failing",
                      "docker image", "failing test"],
    "outage": ["down", "outage", "unreachable", "502", "503", "not responding", "crash", "restarting"],
    "performance": ["slow", "latency", "timeout", "timed out", "high cpu", "p99", "connection pool", "too many connections"],
    "auth_issue": ["login", "log in", "401", "403", "token", "unauthorized", "permission denied", "sso"],
    "data_issue": ["duplicate", "stale", "out of date", "missing data", "wrong total", "empty", "mismatch", "no new rows"],
    "config_error": ["config", "feature flag", "environment variable", "env var", "yaml", "wrong endpoint", "misconfigured"],
}

SEVERITY_ORDER = ["sev1", "sev2", "sev3"]


class RuleLLM:
    """Keyword based stand-in for a model. Runs offline so tests and CI are repeatable.

    rules-v2 is a deliberately different version, used to try the model swap check.
    """

    def __init__(self, version="rules-v1"):
        self.version = version

    def classify(self, title, body, aliases, default_severities):
        text = f"{title} {body}".lower()
        keywords = {k: list(v) for k, v in KEYWORDS.items()}
        if self.version == "rules-v2":
            # v2 treats timeouts as outages and stops looking for "empty" data
            keywords["performance"].remove("timeout")
            keywords["performance"].remove("timed out")
            keywords["outage"] += ["timeout", "timed out"]
            keywords["data_issue"].remove("empty")

        hits = {cat: sum(bool(re.search(r'\b' + re.escape(w), text)) for w in words)
                for cat, words in keywords.items()}
        ranked = sorted(hits.values(), reverse=True)
        category = max(hits, key=hits.get)

        confidence = 0.1
        if ranked[0] > 0:
            confidence = min(1.0, 0.4 + 0.2 * ranked[0])
            if ranked[0] == ranked[1]:
                confidence -= 0.2
        if confidence < 0.5:
            category = "unknown"

        service = match_service(text, aliases)
        severity = default_severities.get(service, "sev3")
        if category == "build_failure":
            severity = "sev3"
        elif category == "outage" and any(p in text for p in ["all users", "every customer", "complete outage"]):
            severity = "sev1"

        return {"category": category, "service": service, "severity": severity, "confidence": round(confidence, 2)}

    def plan(self, state):
        ctx = state.get("context", {})
        steps = []
        runbooks = ctx.get("runbooks") or []
        if runbooks:
            steps += runbooks[0]["steps"]

        info = ctx.get("service_info")
        if info and info["depends_on"] and state["category"] in ("outage", "performance"):
            steps.append("Check these upstream services: " + ", ".join(info["depends_on"]))
        similar = ctx.get("similar_issue")
        if similar and similar.get("resolution"):
            steps.append(f"Similar issue {similar['id']} was fixed like this: {similar['resolution']}")
        if info and state["severity"] == "sev1":
            steps.append(f"Escalate to {info['team']}: {info['escalation']}")

        analysis = f"Classified as {state['category'].replace('_', ' ')} on {state.get('service') or 'an unknown service'}."
        logs = ctx.get("logs") or []
        error_lines = [line for line in logs if "error" in line.lower() or "fail" in line.lower()]
        if error_lines:
            analysis += " First failure in the build log: " + error_lines[0]
        return {"steps": steps, "analysis": analysis}


class ClaudeLLM:
    def __init__(self, model):
        import anthropic
        self.client = anthropic.Anthropic()
        self.version = model

    def _ask(self, prompt):
        reply = self.client.messages.create(model=self.version, max_tokens=800,
                                            messages=[{"role": "user", "content": prompt}])
        text = reply.content[0].text
        return json.loads(text[text.index("{"): text.rindex("}") + 1])

    def classify(self, title, body, aliases, default_severities):
        services = sorted(set(aliases.values()))
        prompt = (
            "Classify this incident. Reply with JSON only: "
            '{"category": one of ' + str(CATEGORIES) + ' or "unknown", '
            '"service": one of ' + str(services) + ' or null, '
            '"severity": "sev1"|"sev2"|"sev3", "confidence": number between 0 and 1}.\n\n'
            f"Title: {title}\nBody: {body}"
        )
        result = self._ask(prompt)
        if result.get("category") not in CATEGORIES:
            result["category"] = "unknown"
            result["confidence"] = min(float(result.get("confidence", 0)), 0.3)
        return result

    def plan(self, state):
        prompt = (
            "You are helping an on-call engineer. Using only the context below, reply with JSON only: "
            '{"analysis": one or two sentences, "steps": list of short action steps}.\n\n'
            f"Incident: {json.dumps(state['incident'])}\n"
            f"Classification: {state['category']} / {state.get('service')} / {state['severity']}\n"
            f"Context: {json.dumps(state.get('context', {}))}"
        )
        return self._ask(prompt)


def get_llm(backend=None, model=None):
    backend = backend or os.getenv("LLM_BACKEND", "rules")
    if backend == "claude":
        return ClaudeLLM(model or os.getenv("LLM_MODEL", "claude-sonnet-5-5"))
    return RuleLLM(model or os.getenv("LLM_MODEL", "rules-v1"))
