"""Dashboard aggregation service combining user-scoped wellness records."""

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.database.models import (
    AssessmentResult,
    BehaviouralInsight,
    CheckIn,
    JournalEntry,
    Recommendation,
    User,
    UserPreference,
)
from app.interaction.mood_service import get_mood_summary, list_mood_entries
from app.interaction.schemas import DashboardResponse, DashboardUserSummary
from app.interaction.time_utils import ensure_utc_iso


def _serialize_datetime(value: Optional[datetime]) -> Optional[str]:
    normalized = ensure_utc_iso(value)
    return normalized.isoformat() if normalized else None


def _try_get_external_insights(db: Session, user_id: UUID) -> Optional[list[dict[str, Any]]]:
    """Reuse Vedant's intelligence analytics service if available in the integrated build."""
    try:
        from app.intelligence import behavioural_analysis  # type: ignore
    except ImportError:
        return None

    for fn_name in ("get_weekly_insights", "get_behavioural_insights", "get_weekly_summary"):
        fn = getattr(behavioural_analysis, fn_name, None)
        if callable(fn):
            try:
                result = fn(db=db, user_id=user_id)
                if isinstance(result, list):
                    return result
                if isinstance(result, dict) and isinstance(result.get("insights"), list):
                    return result["insights"]
            except Exception:
                return None
    return None


def get_dashboard_data(db: Session, current_user: User) -> DashboardResponse:
    """Aggregate authenticated user's mood, journal, assessment, insight, and check-in data."""
    user_id = current_user.id

    prefs: Optional[UserPreference] = (
        db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    )
    preferred_name = getattr(prefs, "preferred_name", None) if prefs else None
    display_name = preferred_name or getattr(current_user, "name", "User")
    journal_analysis_enabled = bool(getattr(prefs, "journal_analysis_enabled", False)) if prefs else False
    checkin_enabled = bool(getattr(prefs, "checkin_enabled", True)) if prefs else True

    mood_summary = get_mood_summary(db=db, user_id=user_id)
    mood_history = list_mood_entries(db=db, user_id=user_id, order="asc", limit=30)

    # Weekly insights: prefer Vedant's analytics service if present, else read stored records.
    weekly_insights = _try_get_external_insights(db, user_id)
    if weekly_insights is None:
        insight_rows = (
            db.query(BehaviouralInsight)
            .filter(BehaviouralInsight.user_id == user_id)
            .order_by(BehaviouralInsight.created_at.desc())
            .limit(5)
            .all()
        )
        weekly_insights = [
            {
                "id": str(row.id),
                "category": getattr(row, "category", None) or getattr(row, "insight_type", "general"),
                "title": getattr(row, "title", None) or "Weekly insight",
                "summary": getattr(row, "summary", None) or getattr(row, "description", ""),
                "created_at": _serialize_datetime(getattr(row, "created_at", None)),
            }
            for row in insight_rows
        ]

    journal_rows = (
        db.query(JournalEntry)
        .filter(JournalEntry.user_id == user_id)
        .order_by(JournalEntry.created_at.desc())
        .limit(5)
        .all()
    )
    recent_journal_entries = [
        {
            "id": str(entry.id),
            "title": entry.title,
            "emotion": entry.emotion,
            "preview": entry.content[:140] + ("..." if len(entry.content) > 140 else ""),
            "created_at": _serialize_datetime(entry.created_at),
            "updated_at": _serialize_datetime(getattr(entry, "updated_at", None)),
        }
        for entry in journal_rows
    ]

    assessment_rows = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user_id)
        .order_by(AssessmentResult.created_at.desc())
        .limit(5)
        .all()
    )
    recent_assessments = [
        {
            "id": str(item.id),
            "assessment_type": getattr(item, "assessment_type", ""),
            "score": getattr(item, "score", 0),
            "severity": getattr(item, "severity", ""),
            "requires_support": bool(getattr(item, "requires_support", False)),
            "created_at": _serialize_datetime(getattr(item, "created_at", None)),
        }
        for item in assessment_rows
    ]

    recommendation_rows = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user_id)
        .order_by(Recommendation.created_at.desc())
        .limit(6)
        .all()
    )
    recommendations = [
        {
            "id": str(rec.id),
            "title": getattr(rec, "title", ""),
            "description": getattr(rec, "description", ""),
            "category": getattr(rec, "category", "general"),
            "duration_minutes": getattr(rec, "duration_minutes", 5),
            "reason": getattr(rec, "reason", None) or "Tailored to your wellness context",
            "helpful": getattr(rec, "helpful", None),
        }
        for rec in recommendation_rows
    ]

    latest_checkin: Optional[CheckIn] = (
        db.query(CheckIn)
        .filter(CheckIn.user_id == user_id)
        .order_by(CheckIn.created_at.desc())
        .first()
    )
    today_utc = datetime.now(timezone.utc).date()
    latest_checkin_dt = ensure_utc_iso(getattr(latest_checkin, "created_at", None)) if latest_checkin else None
    completed_today = bool(latest_checkin_dt and latest_checkin_dt.date() == today_utc)

    checkin_status = {
        "enabled": checkin_enabled,
        "completed_today": completed_today,
        "last_checkin_at": _serialize_datetime(latest_checkin_dt),
        "journal_analysis_enabled": journal_analysis_enabled,
        "onboarding_completed": bool(getattr(prefs, "onboarding_completed", False)) if prefs else False,
    }

    return DashboardResponse(
        user=DashboardUserSummary(
            id=current_user.id,
            name=display_name,
            preferred_name=preferred_name,
        ),
        mood_summary=mood_summary,
        mood_history=mood_history,
        weekly_insights=weekly_insights,
        recent_journal_entries=recent_journal_entries,
        recent_assessments=recent_assessments,
        recommendations=recommendations,
        checkin_status=checkin_status,
    )
