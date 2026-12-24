import asyncio
from typing import Any

import pytest

from app import collaboration
from app.inference import ConfigurationError
from app.orchestration import State, compile_graph
from app.providers import Definition
from app.workflows import Graph, teams


def team() -> Graph:
    return Graph.model_validate(
        {
            "name": "Team",
            "nodes": [
                {
                    "id": key,
                    "label": key,
                    "kind": kind,
                    "value": key if kind in ("Parallel", "Agent") else "",
                    "x": 0,
                    "y": 0,
                }
                for key, kind in [
                    ("s", "Start"),
                    ("p", "Parallel"),
                    ("a", "Agent"),
                    ("b", "Agent"),
                    ("o", "Output"),
                    ("e", "End"),
                ]
            ],
            "edges": [
                {"source": x, "target": y}
                for x, y in [
                    ("s", "p"),
                    ("p", "b"),
                    ("p", "a"),
                    ("a", "o"),
                    ("b", "o"),
                    ("o", "e"),
                ]
            ],
        }
    )


def run(g: Graph) -> Any:
    snapshots = {
        k: {"name": k, "config": {"role": k, "system_prompt": "test"}} for k in "pab"
    }
    return asyncio.run(
        compile_graph(g, snapshots).ainvoke(
            State(text="hello", steps=[], route="", output={})
        )
    )


def test_overlap_and_order(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = asyncio.Barrier(2)

    async def worker(a: Definition, text: str) -> tuple[str, dict[str, str | int]]:
        await asyncio.wait_for(gate.wait(), 2)
        if a.name == "b":
            await asyncio.sleep(0.01)
        return text, {"text": text}

    monkeypatch.setattr(collaboration, "infer", worker)
    result = run(team())
    assert list(result["output"]) == ["b", "a"]
    assert "assigns b" in result["output"]["b"]
    assert [s["node"] for s in result["steps"]] == list("spbaoe")
    g = team()
    g.nodes[1].value = ""
    gate = asyncio.Barrier(2)
    assert run(g)["output"] == {"b": "hello", "a": "hello"}


def test_cancel_sibling(monkeypatch: pytest.MonkeyPatch) -> None:
    cancelled = []

    async def fail(a: Definition, text: str) -> tuple[str, dict[str, str | int]]:
        if a.name == "a":
            raise ValueError("failure")
        try:
            await asyncio.sleep(5)
        finally:
            cancelled.append(a.name)
        raise AssertionError

    monkeypatch.setattr(collaboration, "infer", fail)
    with pytest.raises(ExceptionGroup):
        run(team())
    assert cancelled == ["b"]


def test_bad_group() -> None:
    g = team()
    g.edges[3].target = "e"
    with pytest.raises(ConfigurationError):
        run(g)
    g = team()
    g.edges.pop(1)
    with pytest.raises(ValueError):
        teams(g)
    g = team()
    g.edges.extend([g.edges[1]] * 3)
    with pytest.raises(ValueError):
        teams(g)


def test_invalid_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    async def incomplete(*args: object) -> str:
        return '{"tasks":["one"]}'

    monkeypatch.setattr(collaboration, "chat", incomplete)
    agents = {k: Definition(name=k, role=k, system_prompt="test") for k in "ab"}
    supervisor = Definition(
        name="s", role="s", system_prompt="test", provider="ollama", model="local"
    )
    with pytest.raises(ValueError):
        asyncio.run(
            collaboration.delegate(supervisor, teams(team())["p"][0], agents, "hello")
        )


def test_local_team() -> None:
    import os

    model = os.getenv("TEST_OLLAMA")
    if not model:
        pytest.skip("Opt-in Ollama team")
    g = team()
    snapshots = {
        k: {
            "name": k,
            "config": {
                "role": role,
                "system_prompt": "Be concise.",
                "provider": "ollama",
                "model": model,
                "timeout_seconds": 60,
                "max_tokens": 150,
            },
        }
        for k, role in [("p", "Supervisor"), ("a", "Planner"), ("b", "Reviewer")]
    }
    state = State(text="Organize a book club", steps=[], route="", output={})
    result = asyncio.run(compile_graph(g, snapshots).ainvoke(state))
    assert set(result["output"]) == {"a", "b"}
    assert all(s["task"] for s in result["steps"] if "group" in s)
