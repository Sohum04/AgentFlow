import asyncio
import os

import httpx
import pytest

from app.inference import ConfigurationError, infer
from app.providers import Definition


def test_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    a = Definition(
        name="A",
        role="Helper",
        system_prompt="Summarize",
        provider="openai-compatible",
        model="mock",
    )
    monkeypatch.setenv("OPENAI_MODELS", "mock")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/v1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"text":"ok"}'}}]}
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: client(transport=httpx.MockTransport(respond), **kw),
    )
    assert asyncio.run(infer(a, "sample"))[0] == "ok"
    monkeypatch.setenv("OPENAI_MODELS", "other")
    with pytest.raises(ConfigurationError):
        asyncio.run(infer(a, "sample"))


@pytest.mark.skipif(not os.getenv("TEST_OLLAMA"), reason="Opt-in local model")
def test_local() -> None:
    a = Definition(
        name="A",
        role="Helper",
        system_prompt="Respond briefly",
        provider="ollama",
        model=os.environ["TEST_OLLAMA"],
        timeout_seconds=90,
        max_tokens=80,
    )
    assert asyncio.run(infer(a, "Say hello"))[0]


def test_sequence() -> None:
    from app.orchestration import State, compile_graph
    from app.workflows import Graph

    agents = {
        "a": {
            "name": "One",
            "config": {
                "role": "A",
                "system_prompt": "A",
                "output_schema": {"text": "input"},
            },
        },
        "b": {
            "name": "Two",
            "config": {
                "role": "B",
                "system_prompt": "B",
                "output_schema": {"size": "character_count"},
            },
        },
    }
    graph = Graph.model_validate(
        {
            "name": "sequence",
            "nodes": [
                {"id": key, "kind": kind, "label": key, "value": key, "x": 0, "y": 0}
                for key, kind in [
                    ("s", "Start"),
                    ("a", "Agent"),
                    ("b", "Agent"),
                    ("e", "End"),
                ]
            ],
            "edges": [
                {"source": s, "target": t}
                for s, t in [("s", "a"), ("a", "b"), ("b", "e")]
            ],
        }
    )
    state = State(text="hello", output={}, steps=[], route="")
    result = asyncio.run(compile_graph(graph, agents).ainvoke(state))
    assert result["output"] == {"size": len('{"text": "hello"}')}
    graph.nodes[1].kind = "Parallel"
    with pytest.raises(ConfigurationError):
        compile_graph(graph, agents)
