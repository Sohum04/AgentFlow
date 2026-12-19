from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app

base = "/api/v1/agents"


@pytest.fixture
def owner(db: Session) -> TestClient:
    return register()


def register() -> TestClient:
    client = TestClient(
        app, base_url="https://testserver", headers={"X-AgentFlow": "1"}
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": f"{uuid4()}@example.org", "password": token_urlsafe()},
        ).status_code
        == 201
    )
    return client


def test_templates_and_demo(owner: TestClient) -> None:
    catalog = owner.get("/api/v1/providers").json()
    assert catalog["available"] == ["demo"]
    assert len({t["name"] for t in catalog["templates"]}) == 8
    for template in catalog["templates"]:
        r = owner.post(base, json=template)
        assert r.status_code == 201
        assert r.json()["definition"] == template
        endpoint = f"{base}/{r.json()['id']}/test"
        result = owner.post(endpoint, json={"text": "one two\nthree"}).json()
        assert result == owner.post(endpoint, json={"text": "one two\nthree"}).json()
        assert result["inference"] is False
        assert result["output"]["role"] == template["role"]
        assert result["output"]["text"] == "one two\nthree"
    assert len(owner.get(base + "?limit=3&offset=6").json()) == 2
    assert len(owner.get(base + "?q=research").json()) == 1
    assert owner.get(base + "?q=%25").json() == []


def test_lifecycle(owner: TestClient) -> None:
    data = owner.get("/api/v1/providers").json()["templates"][0]
    row = owner.post(base, json=data).json()
    path = f"{base}/{row['id']}"
    assert owner.get(path).json() == row
    copy = owner.post(path + "/duplicate").json()
    assert copy["id"] != row["id"]
    data.update(name="Updated", output_schema={"length": "word_count"})
    updated = owner.put(path + "?revision=1", json=data).json()
    assert updated["revision"] == 2
    assert updated["definition"] == data
    assert owner.post(path + "/test", json={"text": "a b"}).json()["output"] == {
        "length": 2
    }
    assert owner.put(path + "?revision=1", json=data).status_code == 409
    assert owner.delete(path + "?revision=1").status_code == 409
    assert owner.delete(path + "?revision=2").status_code == 204
    assert owner.get(path).status_code == 404
    assert owner.get(base).json() == [copy]


def test_isolation(owner: TestClient) -> None:
    outsider = register()
    data = owner.get("/api/v1/providers").json()["templates"][0]
    path = base + "/" + owner.post(base, json=data).json()["id"]
    assert TestClient(app).get(path).status_code == 401
    assert outsider.get(base).json() == []
    assert outsider.get(path).status_code == 404
    assert outsider.put(path + "?revision=1", json=data).status_code == 404
    assert outsider.post(path + "/duplicate").status_code == 404
    assert outsider.post(path + "/test", json={"text": "x"}).status_code == 404
    assert outsider.delete(path + "?revision=1").status_code == 404
    assert owner.get(path).status_code == 200


def test_constraints(owner: TestClient) -> None:
    data = owner.get("/api/v1/providers").json()["templates"][0]
    owner.headers.pop("x-agentflow")
    assert owner.post(base, json=data).status_code == 403
    owner.headers["x-agentflow"] = "1"
    for k, v in [
        ("role", " "),
        ("model", "wrong"),
        ("allowed_tools", ["shell"]),
        ("output_schema", {"bad": "unknown"}),
        ("max_iterations", 21),
        ("temperature", -1),
        ("timeout_seconds", 0),
        ("max_tokens", 0),
        ("user_id", str(uuid4())),
        ("name", "a\x00"),
    ]:
        assert owner.post(base, json={**data, k: v}).status_code == 422
    assert owner.post(base, content="x" * 33000).status_code == 413
    for provider in ["ollama", "openai-compatible"]:
        row = owner.post(
            base, json={**data, "provider": provider, "model": "local"}
        ).json()
        assert (
            owner.post(f"{base}/{row['id']}/test", json={"text": "hi"}).status_code
            == 409
        )
