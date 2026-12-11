"""Initial PSYNERGY AI schema with pgvector extension and all 13 tables.

Revision ID: 20261211_0001
Revises:
Create Date: 2026-12-11 23:35:00+00:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "20261211_0001"
down_revision = None
branch_labels = None
depends_on = None

JSONB_VARIANT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
EMBEDDING_VECTOR = Vector(384).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("document_metadata", JSONB_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_documents")),
    )
    op.create_index(
        op.f("ix_knowledge_documents_category"), "knowledge_documents", ["category"], unique=False
    )
    op.create_index(
        op.f("ix_knowledge_documents_created_at"), "knowledge_documents", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_knowledge_documents_external_id"),
        "knowledge_documents",
        ["external_id"],
        unique=True,
    )

    op.create_table(
        "user_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False),
        sa.Column("preferred_name", sa.String(length=120), nullable=True),
        sa.Column("wellness_goals", JSONB_VARIANT, nullable=False),
        sa.Column("preferred_interventions", JSONB_VARIANT, nullable=False),
        sa.Column("memory_enabled", sa.Boolean(), nullable=False),
        sa.Column("journal_analysis_enabled", sa.Boolean(), nullable=False),
        sa.Column("external_ai_consent", sa.Boolean(), nullable=False),
        sa.Column("voice_processing_consent", sa.Boolean(), nullable=False),
        sa.Column("checkin_enabled", sa.Boolean(), nullable=False),
        sa.Column("checkin_preferences", JSONB_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_preferences")),
    )
    op.create_index(
        op.f("ix_user_preferences_user_id"), "user_preferences", ["user_id"], unique=True
    )

    op.create_table(
        "conversation_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_conversation_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversation_sessions")),
    )
    op.create_index(
        op.f("ix_conversation_sessions_created_at"),
        "conversation_sessions",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_sessions_updated_at"),
        "conversation_sessions",
        ["updated_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_sessions_user_id"),
        "conversation_sessions",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("emotion", sa.String(length=64), nullable=True),
        sa.Column("agents_used", JSONB_VARIANT, nullable=False),
        sa.Column("safety_level", sa.String(length=32), nullable=True),
        sa.Column("source_metadata", JSONB_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "role IN ('user', 'assistant', 'system')",
            name=op.f("ck_conversation_messages_valid_message_role"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["conversation_sessions.id"],
            name=op.f("fk_conversation_messages_session_id_conversation_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_conversation_messages_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversation_messages")),
    )
    op.create_index(
        op.f("ix_conversation_messages_created_at"),
        "conversation_messages",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_conversation_messages_session_created",
        "conversation_messages",
        ["session_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_messages_session_id"),
        "conversation_messages",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversation_messages_user_id"),
        "conversation_messages",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "mood_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("emotion", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("sleep_hours", sa.Float(), nullable=True),
        sa.Column("stress_level", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("score >= 1 AND score <= 5", name=op.f("ck_mood_entries_mood_score_range")),
        sa.CheckConstraint(
            "stress_level IS NULL OR (stress_level >= 1 AND stress_level <= 5)",
            name=op.f("ck_mood_entries_stress_level_range"),
        ),
        sa.CheckConstraint(
            "sleep_hours IS NULL OR (sleep_hours >= 0 AND sleep_hours <= 24)",
            name=op.f("ck_mood_entries_sleep_hours_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_mood_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mood_entries")),
    )
    op.create_index(op.f("ix_mood_entries_created_at"), "mood_entries", ["created_at"], unique=False)
    op.create_index(op.f("ix_mood_entries_user_id"), "mood_entries", ["user_id"], unique=False)

    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("emotion", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_journal_entries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_journal_entries")),
    )
    op.create_index(
        op.f("ix_journal_entries_created_at"), "journal_entries", ["created_at"], unique=False
    )
    op.create_index(op.f("ix_journal_entries_user_id"), "journal_entries", ["user_id"], unique=False)

    op.create_table(
        "assessment_results",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("assessment_type", sa.String(length=32), nullable=False),
        sa.Column("answers", JSONB_VARIANT, nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("severity", sa.String(length=64), nullable=False),
        sa.Column("interpretation", sa.Text(), nullable=False),
        sa.Column("requires_support", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "assessment_type IN ('phq9', 'gad7')",
            name=op.f("ck_assessment_results_valid_assessment_type"),
        ),
        sa.CheckConstraint("score >= 0", name=op.f("ck_assessment_results_non_negative_score")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_assessment_results_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment_results")),
    )
    op.create_index(
        op.f("ix_assessment_results_assessment_type"),
        "assessment_results",
        ["assessment_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_results_created_at"),
        "assessment_results",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_results_user_id"), "assessment_results", ["user_id"], unique=False
    )

    op.create_table(
        "behavioural_insights",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("insight_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("supporting_data", JSONB_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_behavioural_insights_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_behavioural_insights")),
    )
    op.create_index(
        op.f("ix_behavioural_insights_created_at"),
        "behavioural_insights",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_behavioural_insights_insight_type"),
        "behavioural_insights",
        ["insight_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_behavioural_insights_user_id"), "behavioural_insights", ["user_id"], unique=False
    )

    op.create_table(
        "intervention_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("intervention_id", sa.String(length=128), nullable=False),
        sa.Column("intervention_type", sa.String(length=64), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_intervention_records_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_intervention_records")),
    )
    op.create_index(
        op.f("ix_intervention_records_created_at"),
        "intervention_records",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_intervention_records_intervention_id"),
        "intervention_records",
        ["intervention_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_intervention_records_user_id"), "intervention_records", ["user_id"], unique=False
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("intervention_id", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("helpful", sa.Boolean(), nullable=True),
        sa.Column("feedback_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_recommendations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendations")),
    )
    op.create_index(
        op.f("ix_recommendations_category"), "recommendations", ["category"], unique=False
    )
    op.create_index(
        op.f("ix_recommendations_created_at"), "recommendations", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_recommendations_intervention_id"),
        "recommendations",
        ["intervention_id"],
        unique=False,
    )
    op.create_index(op.f("ix_recommendations_user_id"), "recommendations", ["user_id"], unique=False)

    op.create_table(
        "checkins",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("mood_score", sa.Integer(), nullable=True),
        sa.Column("stress_level", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "mood_score IS NULL OR (mood_score >= 1 AND mood_score <= 5)",
            name=op.f("ck_checkins_checkin_mood_score_range"),
        ),
        sa.CheckConstraint(
            "stress_level IS NULL OR (stress_level >= 1 AND stress_level <= 5)",
            name=op.f("ck_checkins_checkin_stress_level_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_checkins_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checkins")),
    )
    op.create_index(op.f("ix_checkins_created_at"), "checkins", ["created_at"], unique=False)
    op.create_index(op.f("ix_checkins_user_id"), "checkins", ["user_id"], unique=False)

    op.create_table(
        "knowledge_embeddings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("document_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("embedding", EMBEDDING_VECTOR, nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("embedding_metadata", JSONB_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["knowledge_documents.id"],
            name=op.f("fk_knowledge_embeddings_document_id_knowledge_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_embeddings")),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_embeddings_doc_chunk"),
    )
    op.create_index(
        op.f("ix_knowledge_embeddings_created_at"),
        "knowledge_embeddings",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_knowledge_embeddings_document_id"),
        "knowledge_embeddings",
        ["document_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_knowledge_embeddings_document_id"), table_name="knowledge_embeddings")
    op.drop_index(op.f("ix_knowledge_embeddings_created_at"), table_name="knowledge_embeddings")
    op.drop_table("knowledge_embeddings")

    op.drop_index(op.f("ix_checkins_user_id"), table_name="checkins")
    op.drop_index(op.f("ix_checkins_created_at"), table_name="checkins")
    op.drop_table("checkins")

    op.drop_index(op.f("ix_recommendations_user_id"), table_name="recommendations")
    op.drop_index(op.f("ix_recommendations_intervention_id"), table_name="recommendations")
    op.drop_index(op.f("ix_recommendations_created_at"), table_name="recommendations")
    op.drop_index(op.f("ix_recommendations_category"), table_name="recommendations")
    op.drop_table("recommendations")

    op.drop_index(op.f("ix_intervention_records_user_id"), table_name="intervention_records")
    op.drop_index(op.f("ix_intervention_records_intervention_id"), table_name="intervention_records")
    op.drop_index(op.f("ix_intervention_records_created_at"), table_name="intervention_records")
    op.drop_table("intervention_records")

    op.drop_index(op.f("ix_behavioural_insights_user_id"), table_name="behavioural_insights")
    op.drop_index(op.f("ix_behavioural_insights_insight_type"), table_name="behavioural_insights")
    op.drop_index(op.f("ix_behavioural_insights_created_at"), table_name="behavioural_insights")
    op.drop_table("behavioural_insights")

    op.drop_index(op.f("ix_assessment_results_user_id"), table_name="assessment_results")
    op.drop_index(op.f("ix_assessment_results_created_at"), table_name="assessment_results")
    op.drop_index(op.f("ix_assessment_results_assessment_type"), table_name="assessment_results")
    op.drop_table("assessment_results")

    op.drop_index(op.f("ix_journal_entries_user_id"), table_name="journal_entries")
    op.drop_index(op.f("ix_journal_entries_created_at"), table_name="journal_entries")
    op.drop_table("journal_entries")

    op.drop_index(op.f("ix_mood_entries_user_id"), table_name="mood_entries")
    op.drop_index(op.f("ix_mood_entries_created_at"), table_name="mood_entries")
    op.drop_table("mood_entries")

    op.drop_index(op.f("ix_conversation_messages_user_id"), table_name="conversation_messages")
    op.drop_index(op.f("ix_conversation_messages_session_id"), table_name="conversation_messages")
    op.drop_index("ix_conversation_messages_session_created", table_name="conversation_messages")
    op.drop_index(op.f("ix_conversation_messages_created_at"), table_name="conversation_messages")
    op.drop_table("conversation_messages")

    op.drop_index(op.f("ix_conversation_sessions_user_id"), table_name="conversation_sessions")
    op.drop_index(op.f("ix_conversation_sessions_updated_at"), table_name="conversation_sessions")
    op.drop_index(op.f("ix_conversation_sessions_created_at"), table_name="conversation_sessions")
    op.drop_table("conversation_sessions")

    op.drop_index(op.f("ix_user_preferences_user_id"), table_name="user_preferences")
    op.drop_table("user_preferences")

    op.drop_index(op.f("ix_knowledge_documents_external_id"), table_name="knowledge_documents")
    op.drop_index(op.f("ix_knowledge_documents_created_at"), table_name="knowledge_documents")
    op.drop_index(op.f("ix_knowledge_documents_category"), table_name="knowledge_documents")
    op.drop_table("knowledge_documents")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
