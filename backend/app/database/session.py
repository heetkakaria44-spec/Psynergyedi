"""Synchronous SQLAlchemy engine, session factory, and FastAPI dependency."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _normalize_database_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        # Prefer psycopg v3 if installed, otherwise psycopg2
        try:
            import psycopg  # noqa: F401

            return "postgresql+psycopg://" + url[len("postgresql://") :]
        except ImportError:
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def get_engine(database_url: str | None = None) -> Engine:
    """Create or return the cached SQLAlchemy Engine without connecting on import."""
    global _engine, _session_factory

    if database_url is not None:
        normalized = _normalize_database_url(database_url)
        kwargs: dict[str, Any] = {"future": True}
        if normalized.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            kwargs["pool_pre_ping"] = True
            kwargs["pool_size"] = 5
            kwargs["max_overflow"] = 10
            kwargs["connect_args"] = {"connect_timeout": 3}
        return create_engine(normalized, **kwargs)

    if _engine is None:
        settings = get_settings()
        raw_url = (settings.database_url or "").strip()
        if not raw_url:
            raise ServiceUnavailableError("DATABASE_URL is not configured.")
        normalized = _normalize_database_url(raw_url)
        kwargs = {"future": True}
        if normalized.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            kwargs["pool_pre_ping"] = True
            kwargs["pool_size"] = 5
            kwargs["max_overflow"] = 10
            kwargs["connect_args"] = {"connect_timeout": 3}
        _engine = create_engine(normalized, **kwargs)
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _engine


def SessionLocal() -> Session:
    """Create a new SQLAlchemy Session bound to the configured engine."""
    global _session_factory
    if _session_factory is None:
        engine = get_engine()
        _session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _session_factory()


def reset_engine_cache() -> None:
    """Dispose and clear cached engine/session factory (useful for tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """Canonical FastAPI database session dependency."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection() -> tuple[bool, str | None]:
    """Verify live database connectivity without exposing credentials."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except ServiceUnavailableError as exc:
        return False, exc.detail
    except Exception as exc:
        return False, f"Database connection failed ({type(exc).__name__})"
