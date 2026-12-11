"""Authorised, consent-enforcing longitudinal user context retrieval."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.consent import (
    ConsentSnapshot,
    can_analyse_journal,
    can_read_conversation_history,
    get_user_preference,
)
from app.core.exceptions import NotFoundError
from app.database.models import (
    AssessmentResult,
    ConversationMessage,
    ConversationSession,
    InterventionRecord,
    JournalEntry,
    MoodEntry,
    User,
)


def _iso(dt: Any) -> str | None:
    return dt.isoformat() if dt is not None else None


def load_authorised_user_context(
    db: Session,
    user: User,
    session_id: uuid.UUID | None = None,
    *,
    max_messages: int = 12,
    max_moods: int = 10,
    max_assessments: int = 5,
    max_journals: int = 5,
    max_interventions: int = 10,
) -> dict[str, Any]:
    """Load bounded, consent-scoped context dicts for AgentState (no ORM objects or secrets)."""
    preference = get_user_preference(db, user.id)
    consent = ConsentSnapshot.from_preference(preference)

    # Validate session ownership if a session_id was supplied
    conversation_history: list[dict[str, Any]] = []
    if session_id is not None:
        session_row = db.execute(
            select(ConversationSession).where(
                ConversationSession.id == session_id,
                ConversationSession.user_id == user.id,
            )
        ).scalar_one_or_none()
        if session_row is None:
            raise NotFoundError("Conversation session not found.")

        if can_read_conversation_history(consent):
            msg_rows = (
                db.execute(
                    select(ConversationMessage)
                    .where(
                        ConversationMessage.session_id == session_id,
                        ConversationMessage.user_id == user.id,
                    )
                    .order_by(ConversationMessage.created_at.desc())
                    .limit(max_messages)
                )
                .scalars()
                .all()
            )
            for row in reversed(msg_rows):
                conversation_history.append(
                    {
                        "id": str(row.id),
                        "role": row.role,
                        "content": row.content,
                        "emotion": row.emotion,
                        "safety_level": row.safety_level,
                        "created_at": _iso(row.created_at),
                    }
                )

    mood_rows = (
        db.execute(
            select(MoodEntry)
            .where(MoodEntry.user_id == user.id)
            .order_by(MoodEntry.created_at.desc())
            .limit(max_moods)
        )
        .scalars()
        .all()
    )
    mood_history = [
        {
            "id": str(row.id),
            "score": row.score,
            "emotion": row.emotion,
            "sleep_hours": row.sleep_hours,
            "stress_level": row.stress_level,
            "created_at": _iso(row.created_at),
        }
        for row in reversed(mood_rows)
    ]

    assessment_rows = (
        db.execute(
            select(AssessmentResult)
            .where(AssessmentResult.user_id == user.id)
            .order_by(AssessmentResult.created_at.desc())
            .limit(max_assessments)
        )
        .scalars()
        .all()
    )
    assessment_history = [
        {
            "id": str(row.id),
            "assessment_type": row.assessment_type,
            "score": row.score,
            "severity": row.severity,
            "requires_support": bool(row.requires_support),
            "created_at": _iso(row.created_at),
        }
        for row in reversed(assessment_rows)
    ]

    journal_history: list[dict[str, Any]] = []
    if can_analyse_journal(consent):
        journal_rows = (
            db.execute(
                select(JournalEntry)
                .where(JournalEntry.user_id == user.id)
                .order_by(JournalEntry.created_at.desc())
                .limit(max_journals)
            )
            .scalars()
            .all()
        )
        journal_history = [
            {
                "id": str(row.id),
                "title": row.title,
                "content": row.content,
                "emotion": row.emotion,
                "created_at": _iso(row.created_at),
            }
            for row in reversed(journal_rows)
        ]

    intervention_rows = (
        db.execute(
            select(InterventionRecord)
            .where(InterventionRecord.user_id == user.id)
            .order_by(InterventionRecord.created_at.desc())
            .limit(max_interventions)
        )
        .scalars()
        .all()
    )
    intervention_history = [
        {
            "id": str(row.id),
            "intervention_id": row.intervention_id,
            "intervention_type": row.intervention_type,
            "completed": bool(row.completed),
            "completed_at": _iso(row.completed_at),
            "feedback": row.feedback,
        }
        for row in reversed(intervention_rows)
    ]

    current_preferences = {
        "onboarding_completed": bool(preference.onboarding_completed) if preference else False,
        "preferred_name": preference.preferred_name if preference else None,
        "wellness_goals": list(preference.wellness_goals) if preference else [],
        "preferred_interventions": list(preference.preferred_interventions) if preference else [],
        "checkin_preferences": dict(preference.checkin_preferences) if preference else {},
        **consent.to_dict(),
    }

    user_context = {
        "user_id": str(user.id),
        "name": user.name,
        "preferred_name": preference.preferred_name if preference else None,
        "wellness_goals": list(preference.wellness_goals) if preference else [],
        "preferred_interventions": list(preference.preferred_interventions) if preference else [],
        "consent": consent.to_dict(),
        "recent_mood_count": len(mood_history),
        "recent_assessment_count": len(assessment_history),
        "recent_journal_count": len(journal_history),
    }

    return {
        "user_context": user_context,
        "current_preferences": current_preferences,
        "conversation_history": conversation_history,
        "mood_history": mood_history,
        "assessment_history": assessment_history,
        "journal_history": journal_history,
        "intervention_history": intervention_history,
        "consent": consent,
    }
