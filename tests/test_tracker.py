import json

import httpx
import pytest

from mcp_servers import common, tracker_server
from mcp_servers.common import AuthError, NotFound, RateLimited
from mcp_servers.tracker_server import GitHubTracker, JsonTracker


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(common.time, "sleep", lambda seconds: None)


@pytest.fixture
def tracker(tmp_path):
    issues = [
        {"id": "A-1", "title": "payment api returns 503", "body": "pods restarting after release", "status": "closed", "resolution": "rollback"},
        {"id": "A-2", "title": "slow search page", "body": "latency on search endpoint", "status": "open", "resolution": ""},
    ]
    issues_file = tmp_path / "issues.json"
    issues_file.write_text(json.dumps(issues))
    return JsonTracker(issues_file, tmp_path / "comments.json")


def test_search_finds_matching_issue(tracker):
    hits = tracker.search("payment api 503 errors")
    assert [h["id"] for h in hits] == ["A-1"]


def test_search_returns_nothing_for_unrelated_text(tracker):
    assert tracker.search("completely different words here") == []


def test_get_issue_not_found(tracker):
    with pytest.raises(NotFound):
        tracker.get("A-99")


def test_comments_are_appended(tracker):
    tracker.comment("A-1", "first")
    result = tracker.comment("A-1", "second")
    assert result["comment_count"] == 2


def github_client(handler):
    return httpx.Client(base_url="https://api.github.com", transport=httpx.MockTransport(handler))


def test_github_search_maps_results():
    def handler(request):
        assert request.headers["authorization"] == "Bearer abc"
        return httpx.Response(200, json={"items": [{"number": 7, "title": "db down", "state": "open"}]})
    gh = GitHubTracker("me/repo", "abc", github_client(handler))
    assert gh.search("db")[0]["id"] == "7"


def test_github_401_becomes_auth_error():
    gh = GitHubTracker("me/repo", "bad", github_client(lambda r: httpx.Response(401)))
    with pytest.raises(AuthError):
        gh.get("1")


def test_github_rate_limit_header():
    gh = GitHubTracker("me/repo", "t", github_client(lambda r: httpx.Response(403, headers={"x-ratelimit-remaining": "0"})))
    with pytest.raises(RateLimited):
        gh.get("1")


def test_github_timeout_is_retried_then_succeeds(monkeypatch):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(200, json={"id": 55})

    gh = GitHubTracker("me/repo", "t", github_client(handler))
    monkeypatch.setattr(tracker_server, "get_backend", lambda: gh)
    result = tracker_server.add_comment("1", "hello")
    assert result["ok"] is True
    assert calls["n"] == 3


def test_tool_reports_missing_token(monkeypatch):
    monkeypatch.setenv("TRACKER_BACKEND", "github")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    result = tracker_server.search_issues("anything")
    assert result["ok"] is False
    assert result["error"]["type"] == "auth_error"
