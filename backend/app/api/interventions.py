"""FastAPI endpoints for reviewed wellness interventions and completion logging."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.ai.interventions import get_intervention_by_id, get_intervention_catalogue

try:
    from app.core.security import get_current_user
except ImportError:  # pragma: no cover - active only before Heet merges app.core
    def get_current_user() -> Any:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not yet configured.",
        )


try:
    from app.database.session import get_db
except ImportError:  # pragma: no cover - active only before Heet merges app.database
    def get_db() -> Any:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database session is not yet configured.",
        )


try:
    from app.database.models import InterventionRecord
except ImportError:  # pragma: no cover - active only before Heet merges app.database
    InterventionRecord = None  # type: ignore[assignment]


router = APIRouter(
    prefix="/interventions",
    tags=["Interventions"],
)


class InterventionSourceSchema(BaseModel):
    name: str
    url: str


class InterventionItemSchema(BaseModel):
    id: str
    title: str
    description: str
    category: str
    duration_minutes: int
    steps: list[str]
    suitable_contexts: list[str]
    optional_cautions: list[str]
    source: InterventionSourceSchema


class InterventionListResponse(BaseModel):
    interventions: list[InterventionItemSchema]
    total: int


class InterventionCompleteRequest(BaseModel):
    feedback: str | None = Field(default=None, max_length=1000)


class InterventionCompleteResponse(BaseModel):
    record_id: str
    intervention_id: str
    intervention_type: str
    completed: bool
    completed_at: str
    feedback: str | None = None


def _extract_user_id(current_user: Any) -> uuid.UUID | str:
    raw_id = current_user.get("id") if isinstance(current_user, dict) else getattr(current_user, "id", None)
    if raw_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authenticated user context.",
        )
    if isinstance(raw_id, uuid.UUID):
        return raw_id
    try:
        return uuid.UUID(str(raw_id))
    except ValueError:
        return str(raw_id)


@router.get("", response_model=InterventionListResponse)
def list_interventions(
    category: str | None = Query(default=None, max_length=64),
) -> InterventionListResponse:
    """Return reviewed general wellness activities, optionally filtered by category."""
    catalogue = get_intervention_catalogue()
    if isinstance(category, str) and category.strip():
        target = category.strip().lower()
        catalogue = [item for item in catalogue if item["category"].lower() == target]

    return InterventionListResponse(
        interventions=[InterventionItemSchema(**item) for item in catalogue],
        total=len(catalogue),
    )


@router.post("/{intervention_id}/complete", response_model=InterventionCompleteResponse)
def complete_intervention(
    intervention_id: str,
    payload: InterventionCompleteRequest | None = None,
    current_user: Any = Depends(get_current_user),
    db: Any = Depends(get_db),
) -> InterventionCompleteResponse:
    """Validate and record completion of a reviewed wellness intervention."""
    clean_id = intervention_id.strip()
    if not clean_id or len(clean_id) > 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid intervention identifier.",
        )

    intervention = get_intervention_by_id(clean_id)
    if intervention is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Intervention not found.",
        )

    if InterventionRecord is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Intervention persistence model is not yet available.",
        )

    user_id = _extract_user_id(current_user)
    now = datetime.now(timezone.utc)
    feedback_text = payload.feedback.strip() if payload and payload.feedback else None
    if feedback_text == "":
        feedback_text = None

    record_id = uuid.uuid4()
    try:
        record = InterventionRecord(
            id=record_id,
            user_id=user_id,
            intervention_id=intervention["id"],
            intervention_type=intervention["category"],
            completed=True,
            completed_at=now,
            feedback=feedback_text,
            created_at=now,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception as exc:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to persist intervention completion record.",
        ) from exc

    return InterventionCompleteResponse(
        record_id=str(getattr(record, "id", record_id)),
        intervention_id=intervention["id"],
        intervention_type=intervention["category"],
        completed=True,
        completed_at=now.isoformat(),
        feedback=feedback_text,
    )

