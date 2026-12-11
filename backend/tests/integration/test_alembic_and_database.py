"""Database schema, Alembic migration, constraint, and optional live PostgreSQL tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    KnowledgeDocument,
    KnowledgeEmbedding,
    MoodEntry,
    User,
    UserPreference,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]

EXPECTED_TABLES = {
    "users",
    "user_preferences",
    "conversation_sessions",
    "conversation_messages",
    "mood_entries",
    "journal_entries",
    "assessment_results",
    "behavioural_insights",
    "intervention_records",
    "recommendations",
    "checkins",
    "knowledge_documents",
    "knowledge_embeddings",
}


def test_alembic_upgrade_and_downgrade_sqlite_temp_db(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.sqlite3"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert EXPECTED_TABLES.issubset(tables)
        assert "alembic_version" in tables
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "base")

    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        remaining = set(inspector.get_table_names())
        assert EXPECTED_TABLES.isdisjoint(remaining)
    finally:
        engine.dispose()


def test_database_constraints_and_rollback(db_session) -> None:
    user = User(
        name="Constraint Tester",
        email="constraints@example.com",
        password_hash="hashed_placeholder",
    )
    db_session.add(user)
    db_session.commit()

    # Check mood score bounds (1..5)
    invalid_mood = MoodEntry(
        user_id=user.id,
        score=9,
        emotion="stressed",
    )
    db_session.add(invalid_mood)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Verify rollback left valid user intact and created_at is UTC-aware/present
    fetched_user = db_session.execute(
        select(User).where(User.email == "constraints@example.com")
    ).scalar_one()
    assert fetched_user.id is not None
    assert fetched_user.created_at is not None

    # Verify knowledge_embeddings unique (document_id, chunk_index)
    doc = KnowledgeDocument(
        external_id="kb-unique-chunk-test",
        title="Grounding",
        source="Reference",
        category="grounding",
        content="5-4-3-2-1 grounding technique.",
        document_metadata={},
    )
    db_session.add(doc)
    db_session.commit()

    db_session.add(
        KnowledgeEmbedding(
            document_id=doc.id,
            chunk_text="Chunk 0",
            embedding=[0.1] * 384,
            chunk_index=0,
            embedding_metadata={},
        )
    )
    db_session.commit()

    db_session.add(
        KnowledgeEmbedding(
            document_id=doc.id,
            chunk_text="Duplicate Chunk 0",
            embedding=[0.2] * 384,
            chunk_index=0,
            embedding_metadata={},
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_live_postgresql_and_pgvector_migrations() -> None:
    pg_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not pg_url or not pg_url.startswith("postgresql"):
        pytest.skip("PostgreSQL server unavailable (TEST_DATABASE_URL not configured).")

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", pg_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(pg_url)
    try:
        inspector = inspect(engine)
        assert EXPECTED_TABLES.issubset(set(inspector.get_table_names()))
        with engine.connect() as conn:
            ext = conn.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            ).scalar_one_or_none()
            assert ext == "vector"

            vec_type = conn.execute(
                text(
                    "SELECT format_type(a.atttypid, a.atttypmod) "
                    "FROM pg_attribute a JOIN pg_class c ON a.attrelid = c.oid "
                    "WHERE c.relname = 'knowledge_embeddings' AND a.attname = 'embedding'"
                )
            ).scalar_one()
            assert vec_type == "vector(384)"

        Session = sessionmaker(bind=engine)
        with Session() as session:
            u = User(
                name="PG Smoke User",
                email="pgsmoke@example.com",
                password_hash="argon2_placeholder",
            )
            pref = UserPreference(user=u)
            doc = KnowledgeDocument(
                external_id="pg-kb-001",
                title="PG Vector Check",
                source="PSYNERGY Test",
                category="grounding",
                content="Box breathing",
                document_metadata={"verified": True},
            )
            session.add_all([u, pref, doc])
            session.flush()
            session.add(
                KnowledgeEmbedding(
                    document_id=doc.id,
                    chunk_text="Box breathing",
                    embedding=[0.01] * 384,
                    chunk_index=0,
                    embedding_metadata={"dim": 384},
                )
            )
            session.commit()

            # Unique email constraint check
            session.add(
                User(
                    name="Dup",
                    email="pgsmoke@example.com",
                    password_hash="argon2_placeholder",
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            # Deleting user cascades personal records but preserves knowledge records
            session.delete(u)
            session.commit()
            assert session.query(UserPreference).filter_by(user_id=u.id).count() == 0
            assert session.query(KnowledgeDocument).filter_by(id=doc.id).count() == 1
            assert session.query(KnowledgeEmbedding).filter_by(document_id=doc.id).count() == 1
            session.delete(doc)
            session.commit()
    finally:
        engine.dispose()
