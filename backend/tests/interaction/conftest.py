"""Isolated test fixtures for Amulya's mood, journal, and dashboard APIs.

Registers test-only SQLAlchemy models and auth stubs when Heet's shared
app.database / app.core modules are not yet present on this branch.
"""

from __future__ import annotations

import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.testclient import TestClient
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _ensure_test_shared_modules():
    """Provide isolated SQLite-backed stubs only if shared modules are absent."""
    if "app.database.models" in sys.modules and "app.core.security" in sys.modules:
        return

    try:
        import app.core.security  # noqa: F401
        import app.database.models  # noqa: F401
        import app.database.session  # noqa: F401
        return
    except ImportError:
        pass

    class TestBase(DeclarativeBase):
        pass

    class User(TestBase):
        __tablename__ = "users"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        name: Mapped[str] = mapped_column(String(120), nullable=False)
        email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
        hashed_password: Mapped[str] = mapped_column(String(255), nullable=False, default="hashed")
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class UserPreference(TestBase):
        __tablename__ = "user_preferences"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(
            Uuid(as_uuid=True), ForeignKey("users.id"), unique=True, nullable=False
        )
        onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False)
        preferred_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
        wellness_goals: Mapped[str | None] = mapped_column(Text, nullable=True)
        preferred_interventions: Mapped[str | None] = mapped_column(Text, nullable=True)
        memory_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
        journal_analysis_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
        external_ai_consent: Mapped[bool] = mapped_column(Boolean, default=False)
        voice_processing_consent: Mapped[bool] = mapped_column(Boolean, default=False)
        checkin_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
        checkin_preferences: Mapped[str | None] = mapped_column(Text, nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )
        updated_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class MoodEntry(TestBase):
        __tablename__ = "mood_entries"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        score: Mapped[int] = mapped_column(Integer, nullable=False)
        emotion: Mapped[str] = mapped_column(String(64), nullable=False)
        notes: Mapped[str | None] = mapped_column(Text, nullable=True)
        sleep_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
        stress_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class JournalEntry(TestBase):
        __tablename__ = "journal_entries"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        title: Mapped[str] = mapped_column(String(200), nullable=False)
        content: Mapped[str] = mapped_column(Text, nullable=False)
        emotion: Mapped[str | None] = mapped_column(String(64), nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )
        updated_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class AssessmentResult(TestBase):
        __tablename__ = "assessment_results"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        assessment_type: Mapped[str] = mapped_column(String(32), nullable=False)
        score: Mapped[int] = mapped_column(Integer, nullable=False)
        severity: Mapped[str] = mapped_column(String(64), nullable=False)
        requires_support: Mapped[bool] = mapped_column(Boolean, default=False)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class BehaviouralInsight(TestBase):
        __tablename__ = "behavioural_insights"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
        title: Mapped[str] = mapped_column(String(200), nullable=False)
        summary: Mapped[str] = mapped_column(Text, nullable=False)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class Recommendation(TestBase):
        __tablename__ = "recommendations"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        title: Mapped[str] = mapped_column(String(200), nullable=False)
        description: Mapped[str] = mapped_column(Text, nullable=False)
        category: Mapped[str] = mapped_column(String(64), nullable=False, default="breathing")
        duration_minutes: Mapped[int] = mapped_column(Integer, default=5)
        reason: Mapped[str | None] = mapped_column(Text, nullable=True)
        helpful: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    class CheckIn(TestBase):
        __tablename__ = "checkins"

        id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
        user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
        notes: Mapped[str | None] = mapped_column(Text, nullable=True)
        created_at: Mapped[datetime] = mapped_column(
            DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
        )

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def get_current_user(
        authorization: str | None = Header(default=None),
        db: Session = Depends(get_db),
    ) -> User:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated",
            )
        token_user_id = authorization.removeprefix("Bearer ").strip()
        try:
            uid = UUID(token_user_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            ) from exc
        user = db.query(User).filter(User.id == uid).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )
        return user

    app_pkg = sys.modules.get("app") or types.ModuleType("app")
    app_pkg.__path__ = [str(BACKEND_DIR / "app")]
    sys.modules["app"] = app_pkg

    db_pkg = types.ModuleType("app.database")
    models_mod = types.ModuleType("app.database.models")
    models_mod.Base = TestBase
    models_mod.User = User
    models_mod.UserPreference = UserPreference
    models_mod.MoodEntry = MoodEntry
    models_mod.JournalEntry = JournalEntry
    models_mod.AssessmentResult = AssessmentResult
    models_mod.BehaviouralInsight = BehaviouralInsight
    models_mod.Recommendation = Recommendation
    models_mod.CheckIn = CheckIn

    session_mod = types.ModuleType("app.database.session")
    session_mod.engine = engine
    session_mod.SessionLocal = TestingSessionLocal
    session_mod.get_db = get_db

    core_pkg = types.ModuleType("app.core")
    security_mod = types.ModuleType("app.core.security")
    security_mod.get_current_user = get_current_user

    sys.modules["app.database"] = db_pkg
    sys.modules["app.database.models"] = models_mod
    sys.modules["app.database.session"] = session_mod
    sys.modules["app.core"] = core_pkg
    sys.modules["app.core.security"] = security_mod


_ensure_test_shared_modules()

from app.api.dashboard import router as dashboard_router  # noqa: E402
from app.api.journal import router as journal_router  # noqa: E402
from app.api.mood import router as mood_router  # noqa: E402
from app.database.models import Base, User  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def users(db_session: Session) -> dict[str, User]:
    user_a = User(id=uuid4(), name="Amulya Test", email="amulya@example.com")
    user_b = User(id=uuid4(), name="Other User", email="other@example.com")
    db_session.add_all([user_a, user_b])
    db_session.commit()
    db_session.refresh(user_a)
    db_session.refresh(user_b)
    return {"a": user_a, "b": user_b}


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    app = FastAPI()
    app.include_router(mood_router, prefix="/api/v1")
    app.include_router(journal_router, prefix="/api/v1")
    app.include_router(dashboard_router, prefix="/api/v1")
    return TestClient(app)
