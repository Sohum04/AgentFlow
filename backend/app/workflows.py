from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from .auth import DB, Active
from .database import Agent, Audit, Version, Workflow, WorkflowEdge, WorkflowNode
from .providers import Input
from .toolbox import registry

router = APIRouter(prefix="/api/v1/workflows", tags=["workflows"])
Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]


class Node(Input):
    id: Key
    kind: Literal[
        "Start",
        "Input",
        "Agent",
        "Prompt",
        "Tool",
        "Condition",
        "Parallel",
        "Transform",
        "Approval",
        "Output",
        "End",
    ]
    label: str = Field(max_length=100)
    value: str = Field(default="", max_length=2000)
    x: float = Field(ge=-100000, le=100000)
    y: float = Field(ge=-100000, le=100000)


class Edge(Input):
    source: Key
    target: Key
    route: Literal["", "true", "false"] = ""


class Graph(Input):
    name: str = Field(min_length=1, max_length=100)
    nodes: list[Node] = Field(max_length=100)
    edges: list[Edge] = Field(max_length=200)

    @model_validator(mode="after")
    def unique(self) -> "Graph":
        if len({n.id for n in self.nodes}) != len(self.nodes) or len(
            {(e.source, e.target) for e in self.edges}
        ) != len(self.edges):
            raise ValueError("Duplicate identifiers")
        return self


class Saved(BaseModel):
    id: UUID
    revision: int
    latest: int
    graph: Graph


class Report(BaseModel):
    graph: Graph
    errors: list[str]


def teams(g: Graph) -> dict[str, tuple[list[Node], str]]:
    """Validate fork/join boundaries even for previously published graphs."""
    groups = {}
    nodes = {n.id: n for n in g.nodes}
    for fork in g.nodes:
        if fork.kind != "Parallel":
            continue
        workers = [
            nodes[e.target]
            for e in g.edges
            if e.source == fork.id and e.target in nodes
        ]
        if not 2 <= len(workers) <= 4 or any(w.kind != "Agent" for w in workers):
            raise ValueError(f"{fork.label} — connect two to four Agent workers")
        joins = set()
        for w in workers:
            targets = [e.target for e in g.edges if e.source == w.id]
            if len(targets) != 1 or sum(e.target == w.id for e in g.edges) != 1:
                raise ValueError(f"{w.label} — workers need one input and one output")
            joins.add(targets[0])
        if len(joins) != 1:
            raise ValueError(
                f"{fork.label} — workers must connect to the same destination"
            )
        groups[fork.id] = (workers, joins.pop())
    return groups


def inspect(g: Graph, active: Active, db: DB) -> tuple[Report, dict[str, object]]:
    errors = []
    ids = {n.id for n in g.nodes}
    out: dict[str, list[Edge]] = {i: [] for i in ids}
    incoming = {i: 0 for i in ids}
    for e in g.edges:
        if e.source not in ids or e.target not in ids:
            errors.append("Connection references a missing node")
            continue
        incoming[e.target] += 1
        out[e.source].append(e)
    for kind in ["Start", "End"]:
        if sum(n.kind == kind for n in g.nodes) != 1:
            errors.append(f"Expected exactly one {kind}")
    try:
        tuple(
            TopologicalSorter(
                {i: [e.target for e in edges] for i, edges in out.items()}
            ).static_order()
        )
    except CycleError:
        errors.append("Cycles are unsupported")
    reachable = set()
    queue = [n.id for n in g.nodes if n.kind == "Start"]
    while queue:
        i = queue.pop()
        if i not in reachable:
            reachable.add(i)
            queue.extend(e.target for e in out[i])
    try:
        teams(g)
    except ValueError as exc:
        errors.append(str(exc))
    wanted = {n.value for n in g.nodes if n.kind in {"Agent", "Parallel"} and n.value}
    wanted.update(n.value.partition(":")[0] for n in g.nodes if n.kind == "Tool")
    keys = []
    for key in wanted:
        try:
            keys.append(UUID(key))
        except ValueError:
            pass
    agents: dict[str, object] = {
        str(a.id): {"name": a.name, "revision": a.revision, "config": a.config}
        for a in db.scalars(
            select(Agent).where(Agent.user_id == active.user_id, Agent.id.in_(keys))
        )
    }
    for n in g.nodes:
        edges = out[n.id]
        prefix = (n.label or n.kind) + " — "
        if not n.label:
            errors.append(prefix + "name required")
        if n.id not in reachable:
            errors.append(prefix + "unreachable")
        if n.kind == "Start" and incoming[n.id]:
            errors.append(prefix + "cannot have inputs")
        if n.kind == "Condition":
            if sorted(e.route for e in edges) != ["false", "true"]:
                errors.append(prefix + "connect true and false paths")
        elif any(e.route for e in edges):
            errors.append(prefix + "unexpected route")
        elif n.kind == "Parallel":
            if len(edges) < 2:
                errors.append(prefix + "connect at least two paths")
        elif len(edges) != (0 if n.kind == "End" else 1):
            errors.append(prefix + "invalid number of outgoing connections")
        if (
            n.kind == "Agent" or (n.kind == "Parallel" and n.value)
        ) and n.value not in agents:
            errors.append(prefix + "select an available agent")
        if n.kind == "Tool":
            owner, _, name = n.value.partition(":")
            agent = agents.get(owner)
            if (
                name not in registry
                or not isinstance(agent, dict)
                or name not in agent["config"]["allowed_tools"]
            ):
                errors.append(prefix + "select an agent and permitted tool")
        if (
            n.kind in ("Input", "Prompt", "Condition", "Transform", "Approval")
            and not n.value
        ):
            errors.append(prefix + "configuration required")
    return Report(graph=g, errors=errors), agents


@router.post("/validate")
def validate(g: Graph, active: Active, db: DB) -> Report:
    return inspect(g, active, db)[0]


def owned(id: UUID, active: Active, db: DB, revision: int | None = None) -> Workflow:
    stmt = select(Workflow).where(Workflow.id == id, Workflow.user_id == active.user_id)
    w = db.scalar(stmt.with_for_update() if revision is not None else stmt)
    if not w:
        raise HTTPException(404, "Workflow not found")
    if revision is not None and revision != w.revision:
        raise HTTPException(409, "Draft changed. Reopen it before saving.")
    return w


def saved(w: Workflow) -> Saved:
    return Saved(
        id=w.id,
        revision=w.revision,
        latest=w.latest,
        graph=Graph.model_validate(w.draft),
    )


class Summary(BaseModel):
    id: UUID
    name: str
    latest: int


@router.get("")
def listing(active: Active, db: DB, offset: int = Query(0, ge=0)) -> list[Summary]:
    return [
        Summary(id=w.id, name=w.name, latest=w.latest)
        for w in db.scalars(
            select(Workflow)
            .where(Workflow.user_id == active.user_id)
            .order_by(Workflow.updated_at.desc(), Workflow.id)
            .offset(offset)
            .limit(21)
        )
    ]


@router.get("/{id}")
def read(id: UUID, active: Active, db: DB) -> Saved:
    return saved(owned(id, active, db))


def commit(w: Workflow, db: DB, action: str) -> Saved:
    db.add(Audit(user_id=w.user_id, action=action))
    db.commit()
    return saved(w)


@router.post("", status_code=201)
def create(g: Graph, active: Active, db: DB) -> Saved:
    w = Workflow(user_id=active.user_id, name=g.name, draft=g.model_dump())
    db.add(w)
    return commit(w, db, "workflow_created")


@router.put("/{id}")
def update(id: UUID, revision: int, g: Graph, active: Active, db: DB) -> Saved:
    w = owned(id, active, db, revision)
    w.name = g.name
    w.draft = g.model_dump()
    w.revision += 1
    return commit(w, db, "workflow_saved")


@router.post("/{id}/versions", status_code=201)
def freeze(id: UUID, revision: int, active: Active, db: DB) -> Saved:
    w = owned(id, active, db, revision)
    report, agents = inspect(saved(w).graph, active, db)
    if report.errors:
        raise HTTPException(422, report.errors[0])
    if db.scalar(
        select(Version.id).where(
            Version.workflow_id == id, Version.revision == revision
        )
    ):
        raise HTTPException(409, "Revision already versioned")
    w.latest += 1
    v = Version(
        workflow_id=id, name=w.name, number=w.latest, revision=revision, agents=agents
    )
    db.add(v)
    db.flush()
    for i, n in enumerate(report.graph.nodes):
        db.add(
            WorkflowNode(
                version_id=v.id, key=n.id, ordinal=i, data=n.model_dump(exclude={"id"})
            )
        )
    db.flush()
    for i, e in enumerate(report.graph.edges):
        db.add(WorkflowEdge(version_id=v.id, ordinal=i, **e.model_dump()))
    return commit(w, db, "workflow_versioned")


@router.get("/{id}/versions/{number}")
def history(id: UUID, number: int, active: Active, db: DB) -> Graph:
    owned(id, active, db)
    v = db.scalar(
        select(Version).where(Version.workflow_id == id, Version.number == number)
    )
    if not v:
        raise HTTPException(404, "Version not found")
    return load_graph(db, v)


def load_graph(db: DB, v: Version) -> Graph:
    return Graph(
        name=v.name,
        nodes=[
            Node.model_validate({"id": n.key, **n.data})
            for n in db.scalars(
                select(WorkflowNode)
                .where(WorkflowNode.version_id == v.id)
                .order_by(WorkflowNode.ordinal)
            )
        ],
        edges=[
            Edge.model_validate(e, from_attributes=True)
            for e in db.scalars(
                select(WorkflowEdge)
                .where(WorkflowEdge.version_id == v.id)
                .order_by(WorkflowEdge.ordinal)
            )
        ],
    )
