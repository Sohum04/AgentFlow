"""PostgreSQL owns execution state. Redis transports only an execution UUID."""

import asyncio
import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from celery import Celery  # type: ignore[import-untyped]
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from .database import ROOT, Execution, ToolCall, Version, engine
from .orchestration import State, compile_graph
from .tools import audit
from .workflows import load_graph

broker = os.getenv(
    "REDIS_URL", f"redis+socket://{ROOT}/.runtime/broker/r.sock?virtual_host=0"
)
celery = Celery("agentflow", broker=broker)
celery.conf.update(
    task_default_queue=os.getenv("WORKER_QUEUE", "agentflow"),
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    accept_content=["json"],
    task_serializer="json",
    broker_transport_options={"visibility_timeout": 180, "max_retries": 0},
    broker_connection_timeout=3,
    task_publish_retry=False,
)

Bind = Engine | Connection


def session(bind: Bind) -> Session:
    return Session(
        bind, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


def terminal(row: Execution, status: str, error: str | None = None) -> None:
    row.status = status
    row.finished_at = datetime.now(UTC)
    row.error = error


def transient(exc: Exception) -> bool:
    if isinstance(exc, ExceptionGroup):
        return all(transient(e) for e in exc.exceptions)
    return isinstance(exc, (httpx.TransportError, TimeoutError)) or (
        isinstance(exc, httpx.HTTPStatusError)
        and exc.response.status_code in {429, 502, 503, 504}
    )


async def attempt(
    bind: Bind, id: UUID, count: int, compiled: Any, text: str
) -> dict[str, object]:
    def log(node: str, tool: str, status: str, ms: int) -> None:
        with session(bind) as db:
            db.add(
                ToolCall(
                    execution_id=id,
                    node=node,
                    tool=tool,
                    status=status,
                    attempt=count,
                    duration_ms=ms,
                )
            )
            db.commit()

    token = audit.set(log)
    try:
        state = await compiled.ainvoke(
            State(text=text, output={"text": text}, route="", steps=[]),
            {"recursion_limit": 105},
        )
        return {"output": state["output"], "steps": state["steps"]}
    finally:
        audit.reset(token)


async def run(bind: Bind, id: UUID) -> None:
    for i in range(3):
        with session(bind) as db:
            row = db.get_one(Execution, id, with_for_update=True)
            now = datetime.now(UTC)
            if (
                row.status == "running"
                and row.claimed_at
                and row.claimed_at > now - timedelta(seconds=135)
            ):
                return
            if row.status not in {"queued", "running", "retrying"}:
                return
            if row.attempts >= 3:
                terminal(row, "failed", "Attempt limit reached")
                db.commit()
                return
            row.status = "running"
            row.attempts += 1
            count = row.attempts
            row.claimed_at = now
            v = db.get_one(Version, row.version_id)
            graph = load_graph(db, v)
            db.commit()
        result = None
        error = None
        retry = False
        try:
            compiled = compile_graph(graph, v.agents)
            async with asyncio.timeout(120):
                task = asyncio.create_task(
                    attempt(bind, id, count, compiled, row.input_text)
                )
                try:
                    while not task.done():
                        await asyncio.wait([task], timeout=0.4)
                        with session(bind) as db:
                            current = db.get_one(Execution, id)
                            if current.status != "running" or current.attempts != count:
                                return
                    result = task.result()
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
        except Exception as exc:  # noqa: BLE001 - sanitize worker errors
            retry = count < 3 and transient(exc)
            error = (
                "Temporary provider failure"
                if transient(exc)
                else "Execution failed. Check tool input, model settings and state limits."
            )
        with session(bind) as db:
            row = db.get_one(Execution, id, with_for_update=True)
            if row.status != "running" or row.attempts != count:
                return
            if retry:
                row.status = "retrying"
            else:
                row.result = result
                terminal(row, "failed" if error else "succeeded", error)
            db.commit()
        if not retry:
            return
        await asyncio.sleep(2**i)


def process(execution_id: str) -> None:
    asyncio.run(run(engine, UUID(execution_id)))


job = celery.task(name="agentflow.execute")(process)


def dispatch(id: UUID) -> None:
    job.apply_async(args=[str(id)], task_id=str(id), retry=False)
