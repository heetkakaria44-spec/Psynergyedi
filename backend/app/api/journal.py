"""Digital journal API endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.interaction.journal_service import (
    create_journal_entry,
    delete_journal_entry,
    get_journal_entry,
    list_journal_entries,
    update_journal_entry,
)
from app.interaction.schemas import (
    JournalCreate,
    JournalDeleteResponse,
    JournalResponse,
    JournalUpdate,
)
from app.interaction.time_utils import parse_date_bound

router = APIRouter(
    prefix="/journal",
    tags=["Journal"],
)


def _validate_date_query(value: Optional[str], param_name: str) -> Optional[str]:
    if value is None:
        return None
    try:
        parse_date_bound(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ISO-8601 date for '{param_name}'",
        ) from exc
    return value


@router.post("", response_model=JournalResponse, status_code=status.HTTP_201_CREATED)
def create_entry(
    payload: JournalCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> JournalResponse:
    """Create a private digital journal entry."""
    return create_journal_entry(db=db, user_id=current_user.id, payload=payload)


@router.get("", response_model=list[JournalResponse])
def list_entries(
    search: Optional[str] = Query(default=None, max_length=200),
    emotion: Optional[str] = Query(default=None, max_length=64),
    start_date: Optional[str] = Query(default=None, description="ISO-8601 start date or datetime"),
    end_date: Optional[str] = Query(default=None, description="ISO-8601 end date or datetime"),
    limit: Optional[int] = Query(default=None, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> list[JournalResponse]:
    """Retrieve journal entries owned by the authenticated user."""
    _validate_date_query(start_date, "start_date")
    _validate_date_query(end_date, "end_date")
    return list_journal_entries(
        db=db,
        user_id=current_user.id,
        search=search,
        emotion=emotion,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )


@router.get("/{entry_id}", response_model=JournalResponse)
def read_entry(
    entry_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> JournalResponse:
    """Retrieve a specific journal entry owned by the authenticated user."""
    return get_journal_entry(db=db, user_id=current_user.id, entry_id=entry_id)


@router.patch("/{entry_id}", response_model=JournalResponse)
def patch_entry(
    entry_id: UUID,
    payload: JournalUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> JournalResponse:
    """Update an existing journal entry owned by the authenticated user."""
    return update_journal_entry(
        db=db,
        user_id=current_user.id,
        entry_id=entry_id,
        payload=payload,
    )


@router.delete("/{entry_id}", response_model=JournalDeleteResponse)
def remove_entry(
    entry_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> JournalDeleteResponse:
    """Delete an existing journal entry owned by the authenticated user."""
    deleted_id = delete_journal_entry(db=db, user_id=current_user.id, entry_id=entry_id)
    return JournalDeleteResponse(detail="Journal entry deleted", id=deleted_id)
