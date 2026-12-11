"""Personalised recommendations and feedback API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.intelligence.personalisation import build_personalisation_result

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
    from app.database.models import MoodEntry, Recommendation, UserPreference
except ImportError:  # pragma: no cover - fallback before core integration
    MoodEntry = None  # type: ignore[assignment,misc]
    Recommendation = None  # type: ignore[assignment,misc]
    UserPreference = None  # type: ignore[assignment,misc]

router = APIRouter(
    prefix="/recommendations",
    tags=["Recommendations"],
)


class RecommendationFeedbackRequest(BaseModel):
    helpful: bool
    notes: str | None = Field(default=None, max_length=1000)


def _get_user_id(current_user: Any) -> Any:
    if isinstance(current_user, dict):
        return current_user.get("id")
    return getattr(current_user, "id", None)


@router.get("")
def get_recommendations(
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Generate or retrieve personalised wellness recommendations for the user."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if Recommendation is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation persistence model is not available.",
        )

    preferences: dict[str, Any] = {}
    if UserPreference is not None:
        pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        if pref is not None:
            preferences = {
                "memory_enabled": getattr(pref, "memory_enabled", True),
                "preferred_categories": getattr(pref, "preferred_categories", []) or [],
                "wellness_goals": getattr(pref, "wellness_goals", []) or [],
            }

    mood_history: list[dict[str, Any]] = []
    if preferences.get("memory_enabled", True) and MoodEntry is not None:
        latest_mood = (
            db.query(MoodEntry)
            .filter(MoodEntry.user_id == user_id)
            .order_by(MoodEntry.created_at.desc())
            .first()
        )
        if latest_mood is not None:
            mood_history.append(
                {
                    "score": getattr(latest_mood, "score", None),
                    "stress_level": getattr(latest_mood, "stress_level", None),
                    "emotion": getattr(latest_mood, "emotion", None),
                }
            )

    existing_records = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user_id)
        .order_by(Recommendation.created_at.desc())
        .all()
    )

    feedback_history = [
        {
            "id": str(rec.id),
            "category": rec.category,
            "helpful": rec.helpful,
        }
        for rec in existing_records
        if rec.helpful is not None
    ]
    preferences["recommendation_feedback"] = feedback_history

    state = {
        "user_id": str(user_id),
        "emotion": mood_history[0].get("emotion") if mood_history else None,
        "mood_history": mood_history,
        "current_preferences": preferences,
        "user_context": {
            "recently_suggested_ids": [str(r.id) for r in existing_records[:3]],
        },
    }

    personalisation_output = build_personalisation_result(state, limit=3)
    ranked = personalisation_output["recommendations"]

    # Avoid creating duplicate recommendation rows on repeated GETs when matching
    # unfeedbacked recommendations already exist for the same title.
    existing_by_title = {
        rec.title: rec for rec in existing_records if rec.helpful is None
    }

    persisted: list[dict[str, Any]] = []
    created_any = False
    for item in ranked:
        existing = existing_by_title.get(item["title"])
        if existing is not None:
            rec_obj = existing
        else:
            rec_obj = Recommendation(
                id=uuid.uuid4(),
                user_id=user_id,
                title=item["title"],
                description=item["description"],
                category=item["category"],
                duration_minutes=item["duration_minutes"],
                reason=item["reason"],
                helpful=None,
                feedback_notes=None,
                created_at=datetime.now(timezone.utc),
            )
            db.add(rec_obj)
            created_any = True

        persisted.append(
            {
                "id": str(rec_obj.id),
                "title": rec_obj.title,
                "description": rec_obj.description,
                "category": rec_obj.category,
                "duration_minutes": rec_obj.duration_minutes,
                "reason": rec_obj.reason,
            }
        )

    if created_any:
        db.commit()

    return {
        "recommendations": persisted,
        "metadata": personalisation_output["agent_results"]["personalisation"],
    }


@router.post("/{recommendation_id}/feedback")
def submit_recommendation_feedback(
    recommendation_id: str,
    payload: RecommendationFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Record helpfulness feedback for a recommendation owned by the current user."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if Recommendation is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation persistence model is not available.",
        )

    try:
        rec_uuid = uuid.UUID(recommendation_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid recommendation identifier.",
        ) from exc

    record = db.query(Recommendation).filter(Recommendation.id == rec_uuid).first()
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found.",
        )
    if str(record.user_id) != str(user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this recommendation.",
        )

    record.helpful = payload.helpful
    record.feedback_notes = payload.notes
    db.commit()
    db.refresh(record)

    return {
        "id": str(record.id),
        "helpful": record.helpful,
        "notes": record.feedback_notes,
        "updated": True,
    }
