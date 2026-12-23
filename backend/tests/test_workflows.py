from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app

base = "/api/v1/workflows"


def user() -> TestClient:
    c = TestClient(app, base_url="https://testserver", headers={"X-AgentFlow": "1"})
    assert (
        c.post(
            "/api/v1/auth/register",
            json={"email": f"{uuid4()}@example.org", "password": str(uuid4())},
        ).status_code
        == 201
    )
    return c


def graph() -> dict[str, Any]:
    return {
        "name": "Example",
        "nodes": [
            {"id": k, "label": k, "kind": k, "x": 0, "y": 0, "value": ""}
            for k in ["Start", "End"]
        ],
        "edges": [{"source": "Start", "target": "End", "route": ""}],
    }


def test_versions(db: Session) -> None:
    c = user()
    b = user()
    g = graph()
    path = base + "/" + c.post(base, json=g).json()["id"]
    assert c.post(path + "/versions?revision=1").status_code == 201
    assert c.post(path + "/versions?revision=1").status_code == 409
    assert c.put(path + "?revision=1", json={**g, "edges": []}).status_code == 200
    assert c.put(path + "?revision=1", json=g).status_code == 409
    assert c.post(path + "/versions?revision=2").status_code == 422
    assert c.get(path + "/versions/1").json() == g
    assert b.get(base).json() == []
    assert b.get(path + "/versions/1").status_code == 404
    assert b.put(path + "?revision=2", json=g).status_code == 404
    assert b.post(path + "/versions?revision=2").status_code == 404


def test_validation(db: Session) -> None:
    c = user()
    g = graph()

    def errors() -> str:
        return str(c.post(base + "/validate", json=g).json()["errors"])

    assert errors() == "[]"
    g["nodes"].append({"id": "a", "kind": "Agent", "label": "AI", "x": 0, "y": 0})
    assert "unreachable" in errors() and "available agent" in errors()
    g["edges"].append({"source": "End", "target": "Start"})
    assert "Cycles" in errors()
    g["nodes"].pop(0)
    assert "missing node" in errors() and "one Start" in errors()
    g["nodes"][0]["kind"] = "Condition"
    assert "true and false" in errors() and "configuration required" in errors()
    g["nodes"].append(g["nodes"][0])
    assert c.post(base + "/validate", json=g).status_code == 422


def test_agent_snapshot(db: Session) -> None:
    from sqlalchemy import select

    from app.database import Version

    c = user()
    other = user()
    template = c.get("/api/v1/providers").json()["templates"][0]
    agent = c.post("/api/v1/agents", json=template).json()
    g = graph()
    g["nodes"].append(
        {
            "id": "ai",
            "kind": "Agent",
            "label": "Research",
            "x": 2,
            "y": 0,
            "value": agent["id"],
        }
    )
    g["edges"] = [
        {"source": "Start", "target": "ai"},
        {"source": "ai", "target": "End"},
    ]
    assert other.post(base + "/validate", json=g).json()["errors"]
    w = c.post(base, json=g).json()
    assert c.post(f"{base}/{w['id']}/versions?revision=1").status_code == 201
    assert c.delete(f"/api/v1/agents/{agent['id']}?revision=1").status_code == 204
    snapshot = db.scalars(select(Version).where(Version.workflow_id == w["id"])).one()
    assert agent["id"] in snapshot.agents
    assert c.post(base + "/validate", json=g).json()["errors"]
