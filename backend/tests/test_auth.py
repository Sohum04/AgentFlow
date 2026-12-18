from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import attempts, cookie
from app.database import Audit, Login, User, database, engine
from app.main import app

path = "/api/v1/auth"
headers = {"x-agentflow": "1"}
credentials = {
    "email": f"Tester{token_urlsafe(8)}@example.org",
    "password": token_urlsafe(24),
}


@pytest.fixture
def db() -> Iterator[Session]:
    attempts.clear()
    with engine.connect() as conn:
        txn = conn.begin()
        with Session(
            conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            app.dependency_overrides[database] = lambda: session
            try:
                yield session
            finally:
                app.dependency_overrides.clear()
                txn.rollback()


def client() -> TestClient:
    return TestClient(app, base_url="https://testserver", headers=headers)


def test_lifecycle(db: Session) -> None:
    c = client()
    assert c.get("/api/v1/ready").status_code == 200
    assert c.get(path + "/me").status_code == 401
    r = c.post(path + "/register", json=credentials)
    assert r.status_code == 201
    assert set(r.json()) == {"id", "email"}
    assert r.json()["email"] == credentials["email"].lower()
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "samesite=strict" in r.headers["set-cookie"].lower()
    assert c.get(path + "/me").headers["cache-control"] == "no-store"
    token = c.cookies[cookie]
    uid = r.json()["id"]
    assert (
        db.scalars(select(User).where(User.id == uid))
        .one()
        .password_hash.startswith("$argon2id$")
    )
    assert token != db.scalars(select(Login).where(Login.user_id == uid)).one().digest
    assert (
        c.post(
            path + "/register",
            json={**credentials, "email": credentials["email"].lower()},
        ).status_code
        == 409
    )
    assert c.post(path + "/logout").status_code == 204
    assert (
        c.get(path + "/me", headers={"cookie": f"{cookie}={token}"}).status_code == 401
    )
    assert c.post(path + "/login", json=credentials).status_code == 200
    row = db.scalars(select(Login).where(Login.user_id == uid)).one()
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert c.get(path + "/me").status_code == 401
    assert set(db.scalars(select(Audit.action).where(Audit.user_id == uid))) == {
        "registered",
        "signed_in",
        "session_revoked",
    }


def test_isolation(db: Session) -> None:
    a, b, other = client(), client(), client()
    assert a.post(path + "/register", json=credentials).status_code == 201
    assert (
        b.post(
            path + "/register",
            json={**credentials, "email": f"other{token_urlsafe(8)}@example.org"},
        ).status_code
        == 201
    )
    assert other.post(path + "/login", json=credentials).status_code == 200
    sessions = path + "/sessions"
    target = next(s["id"] for s in other.get(sessions).json() if s["current"])
    assert target not in b.get(sessions).text
    assert b.delete(f"{sessions}/{target}").status_code == 404
    assert other.get(path + "/me").status_code == 200
    assert a.delete(f"{sessions}/{target}").status_code == 204
    assert other.get(path + "/me").status_code == 401
    assert a.get(path + "/me").status_code == 200


def test_validation_and_limits(db: Session) -> None:
    c = client()
    url = path + "/login"
    assert TestClient(app).post(url, json=credentials).status_code == 403
    assert (
        c.post(
            url, json=credentials, headers={"sec-fetch-site": "cross-site"}
        ).status_code
        == 403
    )
    assert c.post(url, content="x" * 5000).status_code == 413
    bad = c.post(url, json={**credentials, "password": "shortsecret"})
    assert bad.status_code == 422 and "shortsecret" not in bad.text
    unknown = c.post(url, json=credentials)
    c.post(path + "/register", json=credentials)
    wrong = c.post(url, json={**credentials, "password": token_urlsafe()})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    for _ in range(20):
        c.post(url, json={})
    assert c.post(url, json=credentials).status_code == 429
