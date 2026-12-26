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


def test_execution(db: Session) -> None:
    c = user()
    other = user()
    template = c.get("/api/v1/providers").json()["templates"][0]
    template["output_schema"] = {"words": "word_count"}
    agent = c.post("/api/v1/agents", json=template).json()["id"]
    steps = [
        ("Start", ""),
        ("Input", "Question"),
        ("Condition", "hello"),
        ("Prompt", "Prefix {{input}}"),
        ("Agent", agent),
        ("Output", "Answer"),
        ("End", ""),
    ]
    nodes = [
        {"id": k, "kind": k, "label": k, "x": 0, "y": 0, "value": v} for k, v in steps
    ]
    edges = [
        {"source": a, "target": b, "route": r}
        for a, b, r in [
            ("Start", "Input", ""),
            ("Input", "Condition", ""),
            ("Condition", "Prompt", "true"),
            ("Condition", "Output", "false"),
            ("Prompt", "Agent", ""),
            ("Agent", "Output", ""),
            ("Output", "End", ""),
        ]
    ]
    w = c.post(base, json={"name": "Route", "nodes": nodes, "edges": edges}).json()[
        "id"
    ]
    p = f"{base}/{w}/versions"
    assert c.post(p + "?revision=1").status_code == 201
    c.delete(f"/api/v1/agents/{agent}?revision=1")
    assert other.post(p + "/1/run", json={"text": "hello"}).status_code == 404
    for text, expected in [("HELLO world", {"words": 3}), ("skip", {"text": "skip"})]:
        r = c.post(p + "/1/run", json={"text": text})
        assert r.status_code == 202
        path = "/api/v1/executions/" + r.json()["id"]
        assert other.get(path).status_code == 404
        done = c.get(path).json()
        assert done["status"] == "succeeded"
        assert done["result"]["output"] == expected
        assert done["result"]["steps"][2]["route"] == (
            "false" if text == "skip" else "true"
        )
    r = c.post(p + "/1/run", json={"text": "hello" + "x" * 3995})
    assert c.get("/api/v1/executions/" + r.json()["id"]).json()["status"] == "failed"


def test_team_execution(db: Session) -> None:
    from test_collaboration import team

    c = user()
    other = user()
    templates = c.get("/api/v1/providers").json()["templates"]
    g = team()
    for node, t in zip(g.nodes[1:4], [templates[-1], *templates[:2]], strict=True):
        node.value = c.post("/api/v1/agents", json=t).json()["id"]
    supervisor = g.nodes[1].value
    g.nodes[1].value = other.post("/api/v1/agents", json=templates[-1]).json()["id"]
    assert c.post(base + "/validate", json=g.model_dump()).json()["errors"]
    g.nodes[1].value = supervisor
    w = c.post(base, json=g.model_dump()).json()
    path = base + "/" + w["id"] + "/versions"
    assert c.post(path + "?revision=1").status_code == 201
    assert c.delete("/api/v1/agents/" + supervisor + "?revision=1").status_code == 204
    r = c.post(path + "/1/run", json={"text": "notes"})
    done = c.get("/api/v1/executions/" + r.json()["id"]).json()
    assert done["status"] == "succeeded"
    assert set(done["result"]["output"]) == {"a", "b"}
    assert done["result"]["steps"][2]["task"]


def test_tool_execution(db: Session) -> None:
    from sqlalchemy import select

    from app.database import ToolCall

    c = user()
    template = c.get("/api/v1/providers").json()["templates"][1]
    agent = c.post("/api/v1/agents", json=template).json()["id"]
    g = graph()
    node = {
        "id": "calc",
        "label": "Calculate",
        "kind": "Tool",
        "value": agent + ":pdf",
        "x": 0,
        "y": 0,
    }
    g["nodes"].append(node)
    g["edges"] = [
        {"source": "Start", "target": "calc"},
        {"source": "calc", "target": "End"},
    ]
    assert c.post(base + "/validate", json=g).json()["errors"]
    node["value"] = agent + ":calculator"
    w = c.post(base, json=g).json()
    p = base + "/" + w["id"] + "/versions"
    assert c.post(p + "?revision=1").status_code == 201
    r = c.post(p + "/1/run", json={"text": "12*3"}).json()
    result = c.get("/api/v1/executions/" + r["id"]).json()
    assert result["result"]["output"]["text"] == "36.0"
    assert (
        db.scalars(select(ToolCall).where(ToolCall.execution_id == r["id"]))
        .one()
        .status
        == "succeeded"
    )


def test_cancel_and_retry(db: Session, monkeypatch: Any) -> None:
    import asyncio
    from uuid import UUID

    import httpx

    from app import executions, worker

    c = user()
    other = user()
    w = c.post(base, json=graph()).json()
    p = base + "/" + w["id"] + "/versions"
    assert c.post(p + "?revision=1").status_code == 201
    monkeypatch.setattr(executions, "dispatch", lambda id: None)

    def queue() -> str:
        return str(c.post(p + "/1/run", json={"text": "hi"}).json()["id"])

    def deliver(id: str) -> None:
        asyncio.run(worker.run(db.get_bind(), UUID(id)))

    id = queue()
    path = "/api/v1/executions/" + id + "/cancel"
    assert other.post(path).status_code == 404
    assert c.post(path).json()["status"] == "cancelled"
    deliver(id)
    assert c.post(path).status_code == 409
    calls = []

    async def flaky(*args: object) -> dict[str, object]:
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("offline")
        return {"output": {"text": "ok"}}

    monkeypatch.setattr(worker, "attempt", flaky)
    id = queue()
    deliver(id)
    deliver(id)
    assert len(calls) == 2
    data = c.get("/api/v1/executions/" + id).json()
    assert data["status"] == "succeeded" and data["attempts"] == 2

    async def offline(*args: object) -> dict[str, object]:
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(worker, "attempt", offline)
    id = queue()
    deliver(id)
    data = c.get("/api/v1/executions/" + id).json()
    assert data["status"] == "failed" and data["attempts"] == 3

    stopped = []

    async def slow(*args: object) -> dict[str, object]:
        try:
            assert c.post("/api/v1/executions/" + id + "/cancel").status_code == 200
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            stopped.append(True)
            raise
        raise AssertionError

    monkeypatch.setattr(worker, "attempt", slow)
    id = queue()
    deliver(id)
    assert stopped and c.get("/api/v1/executions/" + id).json()["status"] == "cancelled"
