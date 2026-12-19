from mcp_servers import ci_server


def test_build_status():
    result = ci_server.get_build_status("b-2001")
    assert result["ok"] and result["data"]["status"] == "failed"


def test_unknown_build():
    result = ci_server.get_build_status("b-9999")
    assert result["error"]["type"] == "not_found"


def test_logs_are_limited():
    result = ci_server.fetch_failure_logs("b-2001", max_lines=2)
    assert len(result["data"]["lines"]) == 2


def test_passing_build_has_no_log_file():
    result = ci_server.fetch_failure_logs("b-2007")
    assert result["ok"] is False
