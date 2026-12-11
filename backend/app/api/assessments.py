"""Assessment API endpoints (PHQ-9 and GAD-7)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.intelligence.assessments import (
    AssessmentValidationError,
    get_assessment_definition,
    list_assessments,
    score_assessment,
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
    from app.database.models import AssessmentResult
except ImportError:  # pragma: no cover - fallback before core integration
    AssessmentResult = None  # type: ignore[assignment,misc]

router = APIRouter(
    prefix="/assessments",
    tags=["Assessments"],
)


class AssessmentSubmitRequest(BaseModel):
    # Use list[Any] so bools and floats are rejected explicitly by validate_answers
    # rather than silently coerced by Pydantic into integers.
    answers: list[Any] = Field(..., description="List of integer responses (0-3).")


def _get_user_id(current_user: Any) -> Any:
    if isinstance(current_user, dict):
        return current_user.get("id")
    return getattr(current_user, "id", None)


@router.get("")
def get_available_assessments(current_user: Any = Depends(get_current_user)) -> dict[str, Any]:
    """Return available psychological screening questionnaires."""
    _ = _get_user_id(current_user)
    return {"assessments": list_assessments()}


@router.get("/history")
def get_assessment_history(
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return assessment history scoped to the authenticated user."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    if AssessmentResult is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assessment persistence model is not available.",
        )

    records = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user_id)
        .order_by(AssessmentResult.created_at.desc())
        .all()
    )

    history = [
        {
            "id": str(rec.id),
            "assessment_type": rec.assessment_type,
            "score": rec.score,
            "severity": rec.severity,
            "interpretation": rec.interpretation,
            "requires_support": bool(rec.requires_support),
            "timestamp": (
                rec.created_at.isoformat()
                if getattr(rec, "created_at", None) is not None
                else datetime.now(timezone.utc).isoformat()
            ),
        }
        for rec in records
    ]
    return {"history": history}


@router.get("/{assessment_type}")
def get_assessment(
    assessment_type: str,
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Return the full questionnaire definition for phq9 or gad7."""
    _ = _get_user_id(current_user)
    try:
        return get_assessment_definition(assessment_type)
    except AssessmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{assessment_type}/submit")
def submit_assessment(
    assessment_type: str,
    payload: AssessmentSubmitRequest,
    db: Session = Depends(get_db),
    current_user: Any = Depends(get_current_user),
) -> dict[str, Any]:
    """Validate, score, and persist a PHQ-9 or GAD-7 submission."""
    user_id = _get_user_id(current_user)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    try:
        result = score_assessment(assessment_type, payload.answers)
    except AssessmentValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    if AssessmentResult is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assessment persistence model is not available.",
        )

    record = AssessmentResult(
        id=uuid.uuid4(),
        user_id=user_id,
        assessment_type=result.assessment_type,
        answers=payload.answers,
        score=result.score,
        severity=result.severity,
        interpretation=result.interpretation,
        requires_support=result.requires_support,
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    response = result.to_dict()
    response["id"] = str(record.id)
    return response
