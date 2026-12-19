import pytest

from mcp_servers import common
from mcp_servers.common import AuthError, RateLimited, UpstreamTimeout, run_tool, with_retry


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(common.time, "sleep", lambda seconds: None)


def flaky(failures, error):
    state = {"calls": 0}

    def fn():
        state["calls"] += 1
        if state["calls"] <= failures:
            raise error
        return "ok"
    return fn, state


def test_retry_succeeds_after_two_timeouts():
    fn, state = flaky(2, UpstreamTimeout("slow"))
    assert with_retry(fn) == "ok"
    assert state["calls"] == 3


def test_retry_gives_up_after_three_attempts():
    fn, state = flaky(10, RateLimited("slow down"))
    with pytest.raises(RateLimited):
        with_retry(fn)
    assert state["calls"] == 3


def test_auth_errors_are_not_retried():
    fn, state = flaky(10, AuthError("bad token"))
    with pytest.raises(AuthError):
        with_retry(fn)
    assert state["calls"] == 1


def test_backoff_delays_double(monkeypatch):
    delays = []
    monkeypatch.setattr(common.time, "sleep", delays.append)
    fn, _ = flaky(10, UpstreamTimeout("slow"))
    with pytest.raises(UpstreamTimeout):
        with_retry(fn, attempts=4, base_delay=0.5)
    assert delays == [0.5, 1.0, 2.0]


def test_run_tool_success():
    assert run_tool(lambda: {"a": 1}) == {"ok": True, "data": {"a": 1}}


def test_run_tool_returns_error_dict():
    fn, _ = flaky(10, AuthError("bad token"))
    result = run_tool(fn)
    assert result == {"ok": False, "error": {"type": "auth_error", "message": "bad token", "retryable": False}}


def test_run_tool_handles_unexpected_exceptions():
    result = run_tool(lambda: 1 / 0)
    assert result["ok"] is False
    assert result["error"]["type"] == "internal"
