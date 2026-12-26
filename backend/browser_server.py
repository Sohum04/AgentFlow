"""Serve Playwright against a disposable, migrated PostgreSQL schema."""

import os
import signal
import subprocess
import sys
from uuid import uuid4

import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app.database import url

# Uvicorn re-raises SIGTERM after graceful shutdown. Unwind the cleanup block.
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
schema = "browser_" + uuid4().hex
admin = create_engine(url)
with admin.begin() as connection:
    connection.execute(CreateSchema(schema))
try:
    os.environ["PGOPTIONS"] = f"-c search_path={schema}"
    os.environ["COOKIE_SECURE"] = "false"
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    os.environ["WORKER_QUEUE"] = schema
    worker = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "celery",
            "-A",
            "app.worker:celery",
            "worker",
            "--pool=solo",
            "--without-gossip",
            "--without-mingle",
            "--without-heartbeat",
            "--loglevel=WARNING",
        ]
    )
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=8011)
    finally:
        worker.terminate()
        worker.wait(timeout=10)
finally:
    with admin.begin() as connection:
        connection.execute(DropSchema(schema, cascade=True))
