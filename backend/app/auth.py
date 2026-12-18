import os
import secrets
from collections import deque
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Annotated
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, SecretStr
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Audit, Login, User, database

router = APIRouter(prefix="/api/v1/auth", tags=["accounts"])
DB = Annotated[Session, Depends(database)]
secure = (
    os.getenv("COOKIE_SECURE", "true" if os.getenv("DATABASE_URL") else "false").lower()
    != "false"
)
cookie = "__Host-agentflow" if secure else "agentflow"
ttl = 12 * 3600
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())
slots = BoundedSemaphore(2)
attempts: deque[tuple[float, str]] = deque()
lock = Lock()


class Credentials(BaseModel, extra="forbid"):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class Account(BaseModel):
    id: UUID
    email: str


class Device(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    current: bool


def throttle(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    with lock:
        now = monotonic()
        while attempts and attempts[0][0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 500 or sum(host == ip for _, host in attempts) >= 20:
            raise HTTPException(429, "Too many attempts. Try again in a minute.")
        attempts.append((now, ip))


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def current(request: Request, db: DB) -> Login:
    token = request.cookies.get(cookie, "")
    login = db.scalar(
        select(Login).where(
            Login.digest == digest(token), Login.expires_at > func.now()
        )
    )
    if not login:
        raise HTTPException(401, "Sign in required")
    return login


Active = Annotated[Login, Depends(current)]


def issue(db: Session, user: User, response: Response, action: str) -> Account:
    token = secrets.token_urlsafe(32)
    db.add(
        Login(
            user_id=user.id,
            digest=digest(token),
            expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
        )
    )
    db.add(Audit(user_id=user.id, action=action))
    db.commit()
    response.set_cookie(
        cookie, token, httponly=True, secure=secure, samesite="strict", max_age=ttl
    )
    return Account(id=user.id, email=user.email)


@router.post("/register", status_code=201, dependencies=[Depends(throttle)])
def register(data: Credentials, db: DB, response: Response) -> Account:
    with slots:
        user = User(
            email=data.email.lower(),
            password_hash=hasher.hash(data.password.get_secret_value()),
        )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Unable to register this address") from exc
    return issue(db, user, response, "registered")


@router.post("/login", dependencies=[Depends(throttle)])
def login(data: Credentials, db: DB, response: Response) -> Account:
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    try:
        with slots:
            hasher.verify(
                user.password_hash if user else dummy, data.password.get_secret_value()
            )
    except VerificationError:
        user = None
    if user is None:
        db.add(Audit(action="login_failed"))
        db.commit()
        raise HTTPException(401, "Invalid email or password")
    return issue(db, user, response, "signed_in")


@router.get("/me")
def me(active: Active, db: DB) -> Account:
    user = db.get_one(User, active.user_id)
    return Account(id=user.id, email=user.email)


@router.get("/sessions")
def sessions(active: Active, db: DB) -> list[Device]:
    rows = db.scalars(
        select(Login)
        .where(Login.user_id == active.user_id, Login.expires_at > func.now())
        .order_by(Login.created_at.desc())
        .limit(50)
    )
    return [
        Device(
            id=row.id,
            created_at=row.created_at,
            expires_at=row.expires_at,
            current=row.id == active.id,
        )
        for row in rows
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke(session_id: UUID, active: Active, db: DB, response: Response) -> None:
    row = db.scalar(
        select(Login)
        .where(Login.id == session_id, Login.user_id == active.user_id)
        .with_for_update()
    )
    if not row:
        raise HTTPException(404, "Session not found")
    if row.id == active.id:
        response.delete_cookie(cookie, secure=secure, httponly=True, samesite="strict")
    db.delete(row)
    db.add(Audit(user_id=active.user_id, action="session_revoked"))
    db.commit()


@router.post("/logout", status_code=204)
def logout(active: Active, db: DB, response: Response) -> None:
    revoke(active.id, active, db, response)
