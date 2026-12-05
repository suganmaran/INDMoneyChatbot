"""API tests (Phase 8)."""

from fastapi.testclient import TestClient

from server.main import app


def test_health():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_ask_returns_shape(monkeypatch):
    from src.models import Answer
    import server.main as main

    monkeypatch.setattr(main, "answer_query", lambda q: Answer(text="ok", source_url="https://amfiindia.com/x", source_label="AMFI", last_updated="2026-01-01", kind="answer"))
    client = TestClient(app)
    r = client.post("/ask", json={"question": "What is expense ratio?"})
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "answer"
    assert body["answer"] == "ok"
    assert body["source_url"] == "https://amfiindia.com/x"


def test_ask_rejects_empty():
    client = TestClient(app)
    r = client.post("/ask", json={"question": ""})
    assert r.status_code == 422
