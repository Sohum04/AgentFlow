import asyncio
from datetime import UTC, datetime
from threading import BoundedSemaphore
from typing import Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from .auth import DB, Active
from .database import Audit, Execution, Version, Workflow
from .inference import ConfigurationError
from .orchestration import State, compile_graph
from .providers import Probe
from .workflows import history

router = APIRouter(prefix="/api/v1", tags=["executions"])


slots = BoundedSemaphore(4)


class Run(BaseModel):
    id: UUID
    status: str
    result: dict[str, object] | None
    error: str | None
    finished_at: datetime | None


async def execute(
    bind: Engine | Connection, id: UUID, compiled: Any, text: str
) -> None:
    result = None
    error = None
    try:
        async with asyncio.timeout(120):
            state = await compiled.ainvoke(
                State(text=text, output={"text": text}, route="", steps=[]),
                {"recursion_limit": 105},
            )
            result = {"output": state["output"], "steps": state["steps"]}
    except TimeoutError:
        error = "Execution timed out."
    except Exception:  # noqa: BLE001 - persist sanitized failures at task boundary
        error = "Execution failed. Check provider availability, JSON output and the 4000-character state limit."
    with Session(bind, join_transaction_mode="create_savepoint") as db:
        row = db.get_one(Execution, id)
        row.result = result
        row.error = error
        row.status = "failed" if error else "succeeded"
        row.finished_at = datetime.now(UTC)
        db.commit()


async def perform(
    bind: Engine | Connection, id: UUID, compiled: Any, text: str
) -> None:
    try:
        await execute(bind, id, compiled, text)
    finally:
        slots.release()


@router.post("/workflows/{id}/versions/{number}/run", status_code=202)
def submit(
    id: UUID, number: int, data: Probe, active: Active, db: DB, tasks: BackgroundTasks
) -> Run:
    graph = history(id, number, active, db)
    v = db.scalars(
        select(Version).where(Version.workflow_id == id, Version.number == number)
    ).one()
    try:
        compiled = compile_graph(graph, v.agents)
    except ConfigurationError as exc:
        raise HTTPException(422, str(exc)) from exc
    row = Execution(version_id=v.id, status="running", input_text=data.text)
    db.add_all([row, Audit(user_id=active.user_id, action="workflow_started")])
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "All execution slots are busy")
    try:
        db.commit()
        tasks.add_task(perform, db.get_bind(), row.id, compiled, data.text)
    except BaseException:
        slots.release()
        raise
    return Run.model_validate(row, from_attributes=True)


@router.get("/executions/{id}")
def read_run(id: UUID, active: Active, db: DB) -> Run:
    row = db.scalar(
        select(Execution)
        .join(Version)
        .join(Workflow)
        .where(Execution.id == id, Workflow.user_id == active.user_id)
    )
    if not row:
        raise HTTPException(404, "Execution not found")
    return Run.model_validate(row, from_attributes=True)
