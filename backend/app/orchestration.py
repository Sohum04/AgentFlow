from collections.abc import Hashable
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .inference import ConfigurationError, endpoint, infer
from .providers import Definition
from .workflows import Graph, Node


class State(TypedDict):
    text: str
    output: dict[str, str | int]
    steps: list[dict[str, str]]
    route: str


def compile_graph(graph: Graph, snapshots: dict[str, Any]) -> Any:
    builder = StateGraph(State)
    agents: dict[str, Definition] = {}

    def step(n: Node) -> Any:
        async def execute(state: State) -> State:
            text = state["text"]
            output = state["output"]
            trace = {"node": n.id, "name": n.label, "kind": n.kind}
            route = ""
            if n.kind == "Prompt":
                text = (
                    n.value.replace("{{input}}", text)
                    if "{{input}}" in n.value
                    else n.value + "\n" + text
                )
                output = {"text": text}
            elif n.kind == "Agent":
                a = agents[n.id]
                text, output = await infer(a, text)
                trace.update(provider=a.provider, model=a.model)
            elif n.kind == "Condition":
                route = "true" if n.value.casefold() in text.casefold() else "false"
                trace["route"] = route
            if len(text) > 4000:
                raise ValueError("State exceeds limit")
            return State(
                text=text, output=output, route=route, steps=[*state["steps"], trace]
            )

        return execute

    def decide(state: State) -> str:
        return state["route"]

    for n in graph.nodes:
        if n.kind in {"Parallel", "Tool", "Transform", "Approval"}:
            raise ConfigurationError(f"{n.kind} execution is unavailable.")
        if n.kind == "Agent":
            frozen = snapshots[n.value]
            a = Definition.model_validate({"name": frozen["name"], **frozen["config"]})
            if a.provider != "demo":
                endpoint(a)
            agents[n.id] = a
        builder.add_node("step_" + n.id, step(n))
    for n in graph.nodes:
        key = "step_" + n.id
        if n.kind == "Start":
            builder.add_edge(START, key)
        if n.kind == "End":
            builder.add_edge(key, END)
        paths: dict[Hashable, str] = {
            e.route: "step_" + e.target for e in graph.edges if e.source == n.id
        }
        if n.kind == "Condition":
            builder.add_conditional_edges(key, decide, paths)
        elif paths:
            builder.add_edge(key, paths[""])
    return builder.compile()
