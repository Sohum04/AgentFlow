from collections.abc import Iterator

import pytest
from sqlalchemy.orm import Session

from app.auth import attempts
from app.database import database, engine
from app.main import app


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
