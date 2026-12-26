from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from .auth import DB, Active
from .database import Audit, Execution, Version, Workflow
from .inference import ConfigurationError
from .orchestration import compile_graph
from .providers import Probe
from .worker import dispatch, terminal
from .workflows import history

router = APIRouter(prefix="/api/v1", tags=["executions"])


class Run(BaseModel):
    id: UUID
    status: str
    attempts: int
    result: dict[str, object] | None
    error: str | None
    finished_at: datetime | None


@router.post("/workflows/{id}/versions/{number}/run", status_code=202)
def submit(id: UUID, number: int, data: Probe, active: Active, db: DB) -> Run:
    graph = history(id, number, active, db)
    v = db.scalars(
        select(Version).where(Version.workflow_id == id, Version.number == number)
    ).one()
    try:
        compile_graph(graph, v.agents)
    except ConfigurationError as exc:
        raise HTTPException(422, str(exc)) from exc
    row = Execution(version_id=v.id, status="queued", input_text=data.text)
    db.add_all([row, Audit(user_id=active.user_id, action="workflow_started")])
    db.commit()
    try:
        dispatch(row.id)
    except Exception as exc:
        db.refresh(row, with_for_update=True)
        if row.status == "queued":
            terminal(row, "failed", "Broker unavailable")
            db.commit()
            raise HTTPException(503, "Cannot enqueue run. Check Redis.") from exc
    return Run.model_validate(row, from_attributes=True)


@router.get("/executions/{id}")
def read_run(id: UUID, active: Active, db: DB) -> Run:
    row = db.scalar(
        select(Execution)
        .execution_options(populate_existing=True)
        .join(Version)
        .join(Workflow)
        .where(Execution.id == id, Workflow.user_id == active.user_id)
    )
    if not row:
        raise HTTPException(404, "Execution not found")
    return Run.model_validate(row, from_attributes=True)


@router.post("/executions/{id}/cancel")
def cancel(id: UUID, active: Active, db: DB) -> Run:
    row = db.scalar(
        select(Execution)
        .execution_options(populate_existing=True)
        .join(Version)
        .join(Workflow)
        .where(Execution.id == id, Workflow.user_id == active.user_id)
        .with_for_update(of=Execution)
    )
    if not row:
        raise HTTPException(404, "Execution not found")
    if row.status not in {"queued", "running", "retrying"}:
        raise HTTPException(409, "Execution already finished")
    terminal(row, "cancelled")
    db.add(Audit(user_id=active.user_id, action="workflow_cancelled"))
    db.commit()
    return Run.model_validate(row, from_attributes=True)
