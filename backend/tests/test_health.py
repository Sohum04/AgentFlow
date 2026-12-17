from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_probe() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "agentflow",
        "version": app.version,
    }


def test_contract() -> None:
    schema = client.get("/openapi.json").json()
    assert "/api/v1/health" in schema["paths"]
    assert client.post("/api/v1/health").status_code == 405
    assert client.get("/health").status_code == 404
