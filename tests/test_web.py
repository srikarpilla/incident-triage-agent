from fastapi.testclient import TestClient

from web.main import app


def test_web_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACKER_COMMENTS_FILE", str(tmp_path / "comments.json"))
    with TestClient(app) as client:
        assert client.get("/health").json() == {"ok": True}
        assert client.get("/api/about").json()["golden_cases"] == 50
        assert len(client.get("/api/examples").json()) == 6
        assert "Incident triage agent" in client.get("/").text

        run = client.post("/api/triage", json={"title": "payment-api is down", "body": "503 for all users"}).json()
        assert run["status"] == "awaiting_approval"
        assert run["category"] == "outage" and run["severity"] == "sev1"
        assert not (tmp_path / "comments.json").exists()          # nothing written before approval

        done = client.post("/api/approve", json={"thread_id": run["thread_id"], "approve": True}).json()
        assert done["status"] == "done" and done["comment_posted"] is True
        assert (tmp_path / "comments.json").exists()

        again = client.post("/api/approve", json={"thread_id": run["thread_id"], "approve": True})
        assert again.status_code == 409


def test_rejection_and_clarification(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACKER_COMMENTS_FILE", str(tmp_path / "comments.json"))
    with TestClient(app) as client:
        run = client.post("/api/triage", json={"title": "checkout-web build error", "body": "yarn build fails",
                                               "build_id": "b-2008"}).json()
        rejected = client.post("/api/approve", json={"thread_id": run["thread_id"], "approve": False}).json()
        assert rejected["comment_posted"] is None or rejected["comment_posted"] is False
        assert not (tmp_path / "comments.json").exists()

        vague = client.post("/api/triage", json={"title": "something is wrong", "body": "please look"}).json()
        assert vague["status"] == "needs_details"


def test_input_is_validated():
    with TestClient(app) as client:
        assert client.post("/api/triage", json={"title": "x"}).status_code == 422
        assert client.post("/api/triage", json={"title": "valid title", "build_id": "../etc"}).status_code == 422
        assert client.post("/api/approve", json={"thread_id": "zzz", "approve": True}).status_code == 422
