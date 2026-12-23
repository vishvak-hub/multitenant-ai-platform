from fastapi.testclient import TestClient

from src.main import app


def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert {"status", "db", "llm"} <= response.json().keys()
