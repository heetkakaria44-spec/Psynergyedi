"""Mood tracking API endpoints."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.interaction.mood_service import (
    create_mood_entry,
    get_mood_summary,
    list_mood_entries,
)
from app.interaction.schemas import MoodCreate, MoodResponse, MoodSummaryResponse

router = APIRouter(
    prefix="/mood",
    tags=["Mood"],
)


def _validate_date_query(value: Optional[str], param_name: str) -> Optional[str]:
    if value is None:
        return None
    from app.interaction.time_utils import parse_date_bound

    try:
        parse_date_bound(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ISO-8601 date for '{param_name}'",
        ) from exc
    return value


@router.post("", response_model=MoodResponse, status_code=status.HTTP_201_CREATED)
def submit_mood(
    payload: MoodCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> MoodResponse:
    """Record a new mood check-in for the authenticated user."""
    return create_mood_entry(db=db, user_id=current_user.id, payload=payload)


@router.get("", response_model=list[MoodResponse])
def get_mood_history(
    start_date: Optional[str] = Query(default=None, description="ISO-8601 start date or datetime"),
    end_date: Optional[str] = Query(default=None, description="ISO-8601 end date or datetime"),
    order: Literal["asc", "desc"] = Query(default="desc"),
    limit: Optional[int] = Query(default=None, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> list[MoodResponse]:
    """List the authenticated user's mood entries."""
    _validate_date_query(start_date, "start_date")
    _validate_date_query(end_date, "end_date")
    return list_mood_entries(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=MoodSummaryResponse)
def read_mood_summary(
    start_date: Optional[str] = Query(default=None, description="ISO-8601 start date or datetime"),
    end_date: Optional[str] = Query(default=None, description="ISO-8601 end date or datetime"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> MoodSummaryResponse:
    """Return descriptive mood, stress, and sleep summary statistics."""
    _validate_date_query(start_date, "start_date")
    _validate_date_query(end_date, "end_date")
    return get_mood_summary(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
    )
