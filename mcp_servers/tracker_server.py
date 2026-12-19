"""MCP server that wraps an issue tracker (local JSON files or the GitHub issues API)."""
import json
import os
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

from mcp_servers.common import (AuthError, NotFound, RateLimited, UpstreamError,
                                UpstreamTimeout, get_token, run_tool)

ROOT = Path(__file__).resolve().parent.parent
mcp = FastMCP("tracker", log_level="WARNING")


STOPWORDS = {"the", "and", "for", "with", "are", "was", "after", "from", "that", "this", "has", "have",
             "not", "all", "users", "since", "when", "again", "but", "its", "our", "out"}


def words(text):
    cleaned = "".join(c if c.isalnum() else " " for c in text.lower())
    return {w for w in cleaned.split() if len(w) > 2 and w not in STOPWORDS}


class JsonTracker:
    def __init__(self, issues_file, comments_file):
        self.issues_file = Path(issues_file)
        self.comments_file = Path(comments_file)

    def _issues(self):
        return json.loads(self.issues_file.read_text())

    def search(self, query, limit=5):
        q = words(query)
        scored = []
        for issue in self._issues():
            score = len(q & words(issue["title"] + " " + issue["body"]))
            if score >= 3:
                scored.append((score, issue))
        scored.sort(key=lambda pair: -pair[0])
        return [{"id": i["id"], "title": i["title"], "status": i["status"], "score": s}
                for s, i in scored[:limit]]

    def get(self, issue_id):
        for issue in self._issues():
            if issue["id"] == issue_id:
                return issue
        raise NotFound(f"issue {issue_id} not found")

    def comment(self, issue_id, body):
        comments = {}
        if self.comments_file.exists():
            comments = json.loads(self.comments_file.read_text())
        comments.setdefault(issue_id, []).append(body)
        self.comments_file.parent.mkdir(parents=True, exist_ok=True)
        self.comments_file.write_text(json.dumps(comments, indent=2))
        return {"issue_id": issue_id, "comment_count": len(comments[issue_id])}


class GitHubTracker:
    def __init__(self, repo, token, client=None):
        self.repo = repo
        self.token = token
        self.client = client or httpx.Client(base_url="https://api.github.com", timeout=10)

    def _request(self, method, path, **kwargs):
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}
        try:
            resp = self.client.request(method, path, headers=headers, **kwargs)
        except httpx.TimeoutException:
            raise UpstreamTimeout("github did not answer in time")
        except httpx.TransportError as err:
            raise UpstreamError(f"network error: {err}")

        if resp.status_code == 401:
            raise AuthError("github rejected the token")
        if resp.status_code == 403 and resp.headers.get("x-ratelimit-remaining") == "0":
            raise RateLimited("github rate limit reached")
        if resp.status_code == 403:
            raise AuthError("token does not have permission for this repo")
        if resp.status_code == 404:
            raise NotFound("not found on github")
        if resp.status_code == 429:
            raise RateLimited("too many requests")
        if resp.status_code >= 500:
            raise UpstreamError(f"github returned {resp.status_code}")
        return resp.json()

    def search(self, query, limit=5):
        data = self._request("GET", "/search/issues",
                             params={"q": f"repo:{self.repo} is:issue {query}", "per_page": limit})
        return [{"id": str(i["number"]), "title": i["title"], "status": i["state"], "score": 1}
                for i in data["items"]]

    def get(self, issue_id):
        i = self._request("GET", f"/repos/{self.repo}/issues/{issue_id}")
        return {"id": str(i["number"]), "title": i["title"], "status": i["state"],
                "body": i.get("body") or "", "resolution": ""}

    def comment(self, issue_id, body):
        c = self._request("POST", f"/repos/{self.repo}/issues/{issue_id}/comments", json={"body": body})
        return {"issue_id": issue_id, "comment_id": c["id"]}


def get_backend():
    if os.getenv("TRACKER_BACKEND", "json") == "github":
        return GitHubTracker(os.getenv("GITHUB_REPO", ""), get_token("GITHUB_TOKEN"))
    comments_file = os.getenv("TRACKER_COMMENTS_FILE", str(ROOT / "data" / "out" / "comments.json"))
    return JsonTracker(ROOT / "data" / "issues.json", comments_file)


@mcp.tool()
def search_issues(query: str, limit: int = 5) -> dict:
    """Search past issues that look like the query. Returns id, title, status and a match score."""
    return run_tool(lambda: get_backend().search(query, limit))


@mcp.tool()
def get_issue(issue_id: str) -> dict:
    """Get one issue with its body and resolution notes."""
    return run_tool(lambda: get_backend().get(issue_id))


@mcp.tool()
def add_comment(issue_id: str, body: str) -> dict:
    """Post a comment on an issue. This writes to the tracker."""
    return run_tool(lambda: get_backend().comment(issue_id, body))


if __name__ == "__main__":
    mcp.run()
