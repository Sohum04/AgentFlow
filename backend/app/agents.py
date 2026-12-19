from datetime import datetime
from typing import get_args
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from .auth import DB, Active
from .database import Agent, Audit
from .providers import Definition, Probe, Result, Source, Tool, providers, templates

router = APIRouter(prefix="/api/v1", tags=["agents"])


class Saved(BaseModel):
    id: UUID
    revision: int
    updated_at: datetime
    definition: Definition


class Catalog(BaseModel):
    templates: list[Definition]
    tools: list[str]
    sources: list[str]
    providers: list[str]
    available: list[str]


@router.get("/providers")
def catalog(active: Active) -> Catalog:
    return Catalog(
        templates=templates(),
        tools=list(get_args(Tool)),
        sources=list(get_args(Source)),
        providers=["demo", "ollama", "openai-compatible"],
        available=list(providers),
    )


def owned(db: DB, active: Active, agent_id: UUID, revision: int | None = None) -> Agent:
    stmt = select(Agent).where(Agent.user_id == active.user_id, Agent.id == agent_id)
    row = db.scalar(stmt.with_for_update() if revision is not None else stmt)
    if row is None:
        raise HTTPException(404, "Agent not found")
    if revision is not None and row.revision != revision:
        raise HTTPException(
            409, "Agent changed. Reopen it to load the latest revision."
        )
    return row


def view(row: Agent) -> Saved:
    return Saved(
        id=row.id,
        revision=row.revision,
        updated_at=row.updated_at,
        definition=Definition.model_validate({"name": row.name, **row.config}),
    )


def record(db: DB, active: Active, action: str) -> None:
    db.add(Audit(user_id=active.user_id, action=action))
    db.commit()


@router.get("/agents")
def listing(
    active: Active,
    db: DB,
    q: str = Query("", max_length=100, pattern=r"^[^\x00]*$"),
    offset: int = Query(0, ge=0, le=1000000),
    limit: int = Query(12, ge=1, le=50),
) -> list[Saved]:
    stmt = select(Agent).where(Agent.user_id == active.user_id)
    if q.strip():
        stmt = stmt.where(Agent.name.icontains(q.strip(), autoescape=True))
    return [
        view(row)
        for row in db.scalars(
            stmt.order_by(Agent.updated_at.desc(), Agent.id).offset(offset).limit(limit)
        )
    ]


@router.post("/agents", status_code=201)
def create(data: Definition, active: Active, db: DB) -> Saved:
    row = Agent(
        user_id=active.user_id, name=data.name, config=data.model_dump(exclude={"name"})
    )
    db.add(row)
    record(db, active, "agent_created")
    return view(row)


@router.get("/agents/{agent_id}")
def read(agent_id: UUID, active: Active, db: DB) -> Saved:
    return view(owned(db, active, agent_id))


@router.put("/agents/{agent_id}")
def update(
    agent_id: UUID,
    data: Definition,
    active: Active,
    db: DB,
    revision: int = Query(ge=1),
) -> Saved:
    row = owned(db, active, agent_id, revision)
    row.name = data.name
    row.config = data.model_dump(exclude={"name"})
    row.revision += 1
    db.flush()
    saved = view(row)
    record(db, active, "agent_updated")
    return saved


@router.post("/agents/{agent_id}/duplicate", status_code=201)
def duplicate(agent_id: UUID, active: Active, db: DB) -> Saved:
    data = view(owned(db, active, agent_id)).definition
    data.name = data.name[:93] + " (copy)"
    return create(data, active, db)


@router.delete("/agents/{agent_id}", status_code=204)
def delete(agent_id: UUID, active: Active, db: DB, revision: int = Query(ge=1)) -> None:
    db.delete(owned(db, active, agent_id, revision))
    record(db, active, "agent_deleted")


@router.post("/agents/{agent_id}/test")
def test_agent(agent_id: UUID, data: Probe, active: Active, db: DB) -> Result:
    agent = view(owned(db, active, agent_id)).definition
    provider = providers.get(agent.provider)
    if provider is None:
        raise HTTPException(409, "Provider is configuration only. Choose demo to test.")
    return provider.run(agent, data)
