"""Behavioural and mood analytics API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.intelligence.behaviour import (
    generate_behavioural_analysis,
    generate_weekly_summary,
)

try:
    from app.database.session import get_db
except ImportError:  # pragma: no cover - fallback before core integration
    def get_db():
        raise RuntimeError("Database session dependency is not configured.")

try:
    from app.core.security import get_current_user
except ImportError:  # pragma: no cover - fallback before core integration
    def get_current_user():
        raise RuntimeError("Authentication dependency is not configured.")

try:
    from app.database.models import (
        AssessmentResult,
        BehaviouralInsight,
        InterventionRecord,
        JournalEntry,
        MoodEntry,
        UserPreference,
    )
except ImportError:  # pragma: no cover - fallback before core integration
    AssessmentResult = None  # type: ignore[assignment,misc]
    BehaviouralInsight = None  # type: ignore[assignment,misc]
    InterventionRecord = None  # type: ignore[assignment,misc]
    JournalEntry = None  # type: ignore[assignment,misc]
    MoodEntry = None  # type: ignore[assignment,misc]
    UserPreference = None  # type: ignore[assignment,misc]

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


def _get_user_id(current_user: Any) -> Any:
    if isinstance(current_user, dict):
        return current_user.get("id")
    return getattr(current_user, "id", None)


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ISO-8601 date: '{value}'.",
        ) from exc


def _load_user_wellness_data(db: Session, user_id: Any) -> dict[str, Any]:
    mood_history: list[dict[str, Any]] = []
    if MoodEntry is not None:
        moods = (
            db.query(MoodEntry)
            .filter(MoodEntry.user_id == user_id)
            .order_by(MoodEntry.created_at.asc())
            .all()
        )
        mood_history = [
            {
                "score": getattr(m, "score", None),
                "emotion": getattr(m, "emotion", None),
                "stress_level": getattr(m, "stress_level", None),
                "sleep_hours": getattr(m, "sleep_hours", None),
                "created_at": getattr(m, "created_at", None),
            }
            for m in moods
        ]

    assessment_history: list[dict[str, Any]] = []
    if AssessmentResult is not None:
        assessments = (
            db.query(AssessmentResult)
            .filter(AssessmentResult.user_id == user_id)
            .order_by(AssessmentResult.created_at.asc())
            .all()
        )
        assessment_history = [
            {
                "assessment_type": getattr(a, "assessment_type", None),
                "score": getattr(a, "score", None),
                "severity": getattr(a, "severity", None),
                "requires_support": getattr(a, "requires_support", False),
                "created_at": getattr(a, "created_at", None),
            }
            for a in assessments
        ]

    journal_consent = False
    if UserPreference is not None:
        pref = (
            db.query(UserPreference)
            .filter(UserPreference.user_id == user_id)
            .first()
        )
        if pref is not None:
            journal_consent = bool(getattr(pref, "journal_analysis_consent", False))

    journal_history: list[dict[str, Any]] = []
    if journal_consent and JournalEntry is not None:
        journals = (
            db.query(JournalEntry)
            .filter(JournalEntry.user_id == user_id)
            .order_by(JournalEntry.created_at.asc())
            .all()
        )
        journal_history = [
            {
                "emotion": getattr(j, "emotion", None),
                "created_at": getattr(j, "created_at", None),
            }
            for j in journals
        ]

    intervention_history: list[dict[str, Any]] = []
    if InterventionRecord is not None:
        interventions = (
            db.query(InterventionRecord)
            .filter(InterventionRecord.user_id == user_id)
            .order_by(InterventionRecord.created_at.asc())
            .all()
        )
        intervention_history = [
            {
                "id": str(getattr(i, "id", "")),
                "created_at": getattr(i, "created_at", None),
            }
            for i in interventions
        ]

    return {
        "mood_history": mood_history,
        "assessment_history": assessment_history,
        "journal_history": journal_history,
        "intervention_history": intervention_history,
        "journal_consent": journal_consent,
    }


def _persist_new_insights_if_needed(
    db: Session,
    user_id: Any,
    patterns: list[dict[str, Any]],
) -> None:
    if BehaviouralInsight is None or not patterns:
        return

    existing_titles = {
        getattr(row, "title", None)
        for row in db.query(BehaviouralInsight)
        .filter(BehaviouralInsight.user_id == user_id)
        .all()
    }

    added = False
    for pattern in patterns:
        title = pattern.get("title")
        if not title or title in existing_titles:
            continue
        insight = BehaviouralInsight(
            id=uuid.uuid4(),
            user_id=user_id,
            insight_type=pattern.get("type", "pattern"),
            title=title,
            description=pattern.get("description", ""),
            supporting_data=pattern.get("supporting_data", {}),
            created_at=datetime.now(timezone.utc),
        )
        db.add(insight)
        existing_titles.add(title)
        added = True

    if added:
        db.commit()


@router.get("/mood")
def get_mood_analytics(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return structured mood, stress, sleep, and emotion analytics."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    start_dt = _parse_iso_dt(start_date)
    end_dt = _parse_iso_dt(end_date)
    data = _load_user_wellness_data(db, user_id)

    analysis = generate_behavioural_analysis(
        mood_history=data["mood_history"],
        assessment_history=data["assessment_history"],
        journal_history=data["journal_history"],
        intervention_history=data["intervention_history"],
        journal_consent=data["journal_consent"],
        start_date=start_dt,
        end_date=end_dt,
    )
    trends = analysis["temporal_trends"]

    return {
        "dates": trends["dates"],
        "mood_scores": trends["daily_mood_averages"],
        "stress_scores": trends["daily_stress_averages"],
        "sleep_hours": trends["daily_sleep_averages"],
        "emotion_distribution": analysis["emotion_distribution"],
        "summary": analysis["descriptive_statistics"],
        "limitations": analysis["limitations"],
    }


@router.get("/behaviour")
def get_behaviour_analytics(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return behavioural trends, detected patterns, and associations."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    start_dt = _parse_iso_dt(start_date)
    end_dt = _parse_iso_dt(end_date)
    data = _load_user_wellness_data(db, user_id)

    analysis = generate_behavioural_analysis(
        mood_history=data["mood_history"],
        assessment_history=data["assessment_history"],
        journal_history=data["journal_history"],
        intervention_history=data["intervention_history"],
        journal_consent=data["journal_consent"],
        start_date=start_dt,
        end_date=end_dt,
    )

    _persist_new_insights_if_needed(db, user_id, analysis["patterns"])

    return {
        "trend": analysis["mood_trend"],
        "insights": analysis["insights"],
        "patterns": analysis["patterns"],
        "supporting_data": {
            "observations_count": analysis["observations_count"],
            "descriptive_statistics": analysis["descriptive_statistics"],
            "associations": analysis["associations"],
        },
        "limitations": analysis["limitations"],
    }


@router.get("/weekly-summary")
def get_weekly_summary(
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return a 7-day wellness summary based on actual recorded data."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    data = _load_user_wellness_data(db, user_id)
    summary = generate_weekly_summary(
        mood_history=data["mood_history"],
        intervention_history=data["intervention_history"],
    )

    return {
        "period_start": summary["period_start"],
        "period_end": summary["period_end"],
        "observations_count": summary["observations_count"],
        "summary": summary["summary"],
        "weekly_metrics": summary["weekly_metrics"],
        "insights": summary["insights"],
        "recommendations": summary["recommendations"],
    }
