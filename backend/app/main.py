import json
import logging
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import RequestResponseEndpoint

from .agents import router as agents_router
from .auth import DB, router
from .database import Agent, Audit, Login, User
from .executions import router as executions
from .workflows import router as workflows

app = FastAPI(title="AgentFlow", version="0.1.0")
app.include_router(router)
app.include_router(agents_router)
app.include_router(workflows)
app.include_router(executions)
logger = logging.getLogger("uvicorn.error")


class Health(BaseModel):
    service: Literal["agentflow"] = "agentflow"
    status: Literal["ok"] = "ok"
    version: str


@app.get("/api/v1/health", tags=["system"])
def health() -> Health:
    """Process liveness only. No external services are probed."""
    result = Health(version=app.version)
    logger.info(json.dumps({"event": "health", **result.model_dump()}))
    return result


@app.middleware("http")
async def protect(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if not request.url.path.startswith(
        (
            "/api/v1/auth",
            "/api/v1/agents",
            "/api/v1/providers",
            "/api/v1/workflows",
            "/api/v1/executions",
        )
    ):
        return await call_next(request)
    if request.method not in {"GET", "HEAD"}:
        if (
            request.headers.get("x-agentflow") != "1"
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "Missing or invalid request headers"}, 403)
        length = request.headers.get("content-length", "0")
        if (
            not length.isdigit()
            or len(length) > 7
            or int(length)
            > (
                4096
                if request.url.path.startswith("/api/v1/auth")
                else 1048576
                if request.url.path.startswith("/api/v1/workflows")
                else 32768
            )
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse({"detail": "Request too large"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        {
            "detail": "Invalid input. Check email and password length (12–128)."
            if request.url.path in ("/api/v1/auth/login", "/api/v1/auth/register")
            else "Invalid input"
        },
        422,
    )


@app.exception_handler(SQLAlchemyError)
async def unavailable(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error('{"event":"database_error"}')
    return JSONResponse({"detail": "Database unavailable"}, 503)


@app.get("/api/v1/ready", tags=["system"])
def ready(db: DB) -> dict[str, str]:
    from .database import Execution, Version, Workflow, WorkflowEdge, WorkflowNode

    for model in (Workflow, Version, WorkflowNode, WorkflowEdge, Execution):
        db.execute(select(model).limit(0))
    db.execute(
        select(User.id, Login.id, Audit.id, Agent.id)
        .select_from(User)
        .outerjoin(Agent, Agent.user_id == User.id)
        .outerjoin(Login, Login.user_id == User.id)
        .outerjoin(Audit, Audit.user_id == User.id)
        .limit(0)
    )
    return {"status": "ready"}
