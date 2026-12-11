"""Optional wellness check-ins and check-in preferences API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.intelligence.checkins import VALID_FREQUENCIES, compute_next_checkin_suggestion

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
    from app.database.models import CheckIn, UserPreference
except ImportError:  # pragma: no cover - fallback before core integration
    CheckIn = None  # type: ignore[assignment,misc]
    UserPreference = None  # type: ignore[assignment,misc]

router = APIRouter(
    prefix="/checkins",
    tags=["Check-ins"],
)


class CheckInCreateRequest(BaseModel):
    mood_score: int = Field(..., ge=1, le=5)
    stress_level: int = Field(..., ge=1, le=5)
    notes: str | None = Field(default=None, max_length=1000)


class CheckInPreferencesRequest(BaseModel):
    enabled: bool
    frequency: str = Field(default="daily")


def _get_user_id(current_user: Any) -> Any:
    if isinstance(current_user, dict):
        return current_user.get("id")
    return getattr(current_user, "id", None)


@router.get("")
def get_checkins(
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return user check-in history and optional check-in preferences."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if CheckIn is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CheckIn persistence model is not available.",
        )

    records = (
        db.query(CheckIn)
        .filter(CheckIn.user_id == user_id)
        .order_by(CheckIn.created_at.desc())
        .all()
    )

    enabled = True
    frequency = "daily"
    if UserPreference is not None:
        pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        if pref is not None:
            enabled = bool(getattr(pref, "checkin_enabled", True))
            prefs_dict = getattr(pref, "checkin_preferences", None) or {}
            if isinstance(prefs_dict, dict):
                frequency = str(prefs_dict.get("frequency", "daily"))

    last_at = getattr(records[0], "created_at", None) if records else None
    suggestion = compute_next_checkin_suggestion(last_at, enabled=enabled, frequency=frequency)

    return {
        "checkins": [
            {
                "id": str(r.id),
                "mood_score": r.mood_score,
                "stress_level": r.stress_level,
                "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "preferences": {
            "enabled": enabled,
            "frequency": frequency,
        },
        "next_checkin": suggestion,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_checkin(
    payload: CheckInCreateRequest,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Create a new optional wellness check-in."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if CheckIn is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CheckIn persistence model is not available.",
        )

    now = datetime.now(timezone.utc)
    record = CheckIn(
        id=uuid.uuid4(),
        user_id=user_id,
        mood_score=payload.mood_score,
        stress_level=payload.stress_level,
        notes=payload.notes,
        created_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": str(record.id),
        "mood_score": record.mood_score,
        "stress_level": record.stress_level,
        "notes": record.notes,
        "created_at": record.created_at.isoformat() if record.created_at else now.isoformat(),
    }


@router.patch("/preferences")
def update_checkin_preferences(
    payload: CheckInPreferencesRequest,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Update optional in-app check-in preferences."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if payload.frequency not in VALID_FREQUENCIES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid frequency '{payload.frequency}'. Valid options: {', '.join(VALID_FREQUENCIES)}.",
        )
    if UserPreference is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="UserPreference persistence model is not available.",
        )

    pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if pref is None:
        pref = UserPreference(
            id=uuid.uuid4(),
            user_id=user_id,
            checkin_enabled=payload.enabled,
            checkin_preferences={"frequency": payload.frequency},
        )
        db.add(pref)
    else:
        pref.checkin_enabled = payload.enabled
        pref.checkin_preferences = {"frequency": payload.frequency}

    db.commit()
    db.refresh(pref)

    return {
        "enabled": bool(pref.checkin_enabled),
        "frequency": payload.frequency,
    }
