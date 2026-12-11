"""Shared pytest fixtures testing Amulya's interaction layer against Heet's canonical core."""

from __future__ import annotations

import os
import sys
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "SECRET_KEY", "test-only-secret-key-for-psynergy-interaction-suite-123456"
)

from app.api.auth import clear_login_rate_limits  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.models import User, UserPreference  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_interaction_test_state() -> Generator[None, None, None]:
    clear_login_rate_limits()
    get_settings.cache_clear()
    yield
    clear_login_rate_limits()


@pytest.fixture()
def db_engine():
    """Disposable in-memory SQLite engine using canonical SQLAlchemy models."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=db_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def users(db_session: Session) -> dict[str, User]:
    user_a = User(
        id=uuid4(),
        name="Amulya Test",
        email="amulya@example.com",
        password_hash=hash_password("SecurePass123!"),
        is_active=True,
    )
    user_b = User(
        id=uuid4(),
        name="Other User",
        email="other@example.com",
        password_hash=hash_password("SecurePass456!"),
        is_active=True,
    )
    db_session.add_all([user_a, user_b])
    db_session.flush()
    db_session.add_all([UserPreference(user_id=user_a.id), UserPreference(user_id=user_b.id)])
    db_session.commit()
    db_session.refresh(user_a)
    db_session.refresh(user_b)
    return {"a": user_a, "b": user_b}


def auth_headers(user: User) -> dict[str, str]:
    """Build real JWT Bearer headers accepted by app.core.security.get_current_user."""
    token = create_access_token(subject=user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def client(db_engine) -> Generator[TestClient, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=db_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
