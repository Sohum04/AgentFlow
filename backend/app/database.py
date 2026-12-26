import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from dotenv import load_dotenv
from sqlalchemy import (
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
url = os.getenv(
    "DATABASE_URL", f"postgresql+psycopg:///postgres?host={ROOT}/.runtime/socket"
)
engine = create_engine(
    url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 3}
)


def database() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as db:
        yield db


class Base(DeclarativeBase):
    pass


class Record(Base):
    __abstract__ = True
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Record):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str]


class Login(Record):
    __tablename__ = "sessions"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Audit(Record):
    __tablename__ = "audit_events"
    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(40))


class Agent(Record):
    __tablename__ = "agents"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    config: Mapped[dict[str, object]] = mapped_column(JSONB)
    revision: Mapped[int] = mapped_column(default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Workflow(Record):
    __tablename__ = "workflows"
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    draft: Mapped[dict[str, object]] = mapped_column(JSONB)
    revision: Mapped[int] = mapped_column(default=1)
    latest: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Version(Record):
    __tablename__ = "workflow_versions"
    __table_args__ = (
        UniqueConstraint("workflow_id", "number"),
        UniqueConstraint("workflow_id", "revision"),
    )
    workflow_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflows.id", ondelete="CASCADE")
    )
    number: Mapped[int]
    revision: Mapped[int]
    name: Mapped[str] = mapped_column(String(100))
    agents: Mapped[dict[str, object]] = mapped_column(JSONB)


class WorkflowNode(Base):
    __tablename__ = "workflow_nodes"
    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflow_versions.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    ordinal: Mapped[int]
    data: Mapped[dict[str, object]] = mapped_column(JSONB)


class WorkflowEdge(Base):
    __tablename__ = "workflow_edges"
    __table_args__ = tuple(
        ForeignKeyConstraint(
            ["version_id", side],
            ["workflow_nodes.version_id", "workflow_nodes.key"],
            ondelete="CASCADE",
        )
        for side in ("source", "target")
    )
    version_id: Mapped[UUID] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(64), primary_key=True)
    target: Mapped[str] = mapped_column(String(64), primary_key=True)
    ordinal: Mapped[int]
    route: Mapped[str] = mapped_column(String(5))


class Execution(Record):
    __tablename__ = "executions"
    version_id: Mapped[UUID] = mapped_column(
        ForeignKey("workflow_versions.id"), index=True
    )
    status: Mapped[str] = mapped_column(String(16))
    input_text: Mapped[str]
    result: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    error: Mapped[str | None]
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(server_default="0")
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ToolCall(Record):
    __tablename__ = "tool_calls"
    execution_id: Mapped[UUID] = mapped_column(
        ForeignKey("executions.id", ondelete="CASCADE"), index=True
    )
    node: Mapped[str]
    tool: Mapped[str]
    attempt: Mapped[int]
    status: Mapped[str]
    duration_ms: Mapped[int]
