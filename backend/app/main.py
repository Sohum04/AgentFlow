import json
import logging
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="AgentFlow", version="0.1.0")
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
