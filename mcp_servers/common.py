"""Retry, auth and error handling shared by the three MCP servers."""
import os
import time


class ToolFailure(Exception):
    kind = "internal"
    retryable = False


class UpstreamTimeout(ToolFailure):
    kind = "timeout"
    retryable = True


class UpstreamError(ToolFailure):
    kind = "upstream_error"
    retryable = True


class RateLimited(ToolFailure):
    kind = "rate_limited"
    retryable = True


class AuthError(ToolFailure):
    kind = "auth_error"
    retryable = False


class NotFound(ToolFailure):
    kind = "not_found"
    retryable = False


def get_token(env_name):
    token = os.getenv(env_name)
    if not token:
        raise AuthError(f"{env_name} is not set")
    return token


def with_retry(fn, attempts=3, base_delay=0.5):
    """Call fn, retrying retryable failures with exponential backoff (0.5s, 1s, 2s...)."""
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except ToolFailure as err:
            if not err.retryable or attempt == attempts:
                raise
            time.sleep(base_delay * 2 ** (attempt - 1))


def run_tool(fn):
    """Run fn with retries and always return a plain dict, never raise.

    Success: {"ok": True, "data": ...}
    Failure: {"ok": False, "error": {"type", "message", "retryable"}}
    """
    try:
        return {"ok": True, "data": with_retry(fn)}
    except ToolFailure as err:
        return {"ok": False, "error": {"type": err.kind, "message": str(err), "retryable": err.retryable}}
    except Exception as err:
        return {"ok": False, "error": {"type": "internal", "message": str(err), "retryable": False}}
