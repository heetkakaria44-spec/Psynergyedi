"""Database-backed private digital journal service functions."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.models import JournalEntry
from app.interaction.schemas import JournalCreate, JournalResponse, JournalUpdate
from app.interaction.time_utils import ensure_utc_iso, parse_date_bound


def _to_journal_response(entry: JournalEntry) -> JournalResponse:
    return JournalResponse(
        id=entry.id,
        user_id=entry.user_id,
        title=entry.title,
        content=entry.content,
        emotion=entry.emotion,
        created_at=ensure_utc_iso(entry.created_at) or datetime.now(timezone.utc),
        updated_at=ensure_utc_iso(entry.updated_at),
    )


def _get_owned_entry(db: Session, user_id: UUID, entry_id: UUID) -> JournalEntry:
    entry = (
        db.query(JournalEntry)
        .filter(JournalEntry.id == entry_id, JournalEntry.user_id == user_id)
        .first()
    )
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found",
        )
    return entry


def create_journal_entry(db: Session, user_id: UUID, payload: JournalCreate) -> JournalResponse:
    """Create a private journal entry belonging to the authenticated user."""
    now_utc = datetime.now(timezone.utc)
    entry = JournalEntry(
        id=uuid4(),
        user_id=user_id,
        title=payload.title,
        content=payload.content,
        emotion=payload.emotion,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _to_journal_response(entry)


def list_journal_entries(
    db: Session,
    user_id: UUID,
    search: Optional[str] = None,
    emotion: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
) -> list[JournalResponse]:
    """List the authenticated user's journal entries with optional search and date filters."""
    query = db.query(JournalEntry).filter(JournalEntry.user_id == user_id)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                JournalEntry.title.ilike(pattern),
                JournalEntry.content.ilike(pattern),
            )
        )

    if emotion and emotion.strip():
        query = query.filter(JournalEntry.emotion == emotion.strip().lower())

    start_dt = parse_date_bound(start_date, is_end=False)
    end_dt = parse_date_bound(end_date, is_end=True)

    if start_dt is not None:
        query = query.filter(JournalEntry.created_at >= start_dt)
    if end_dt is not None:
        query = query.filter(JournalEntry.created_at <= end_dt)

    query = query.order_by(JournalEntry.created_at.desc())

    if offset > 0:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)

    return [_to_journal_response(entry) for entry in query.all()]


def get_journal_entry(db: Session, user_id: UUID, entry_id: UUID) -> JournalResponse:
    """Fetch a single journal entry owned by the authenticated user."""
    entry = _get_owned_entry(db, user_id, entry_id)
    return _to_journal_response(entry)


def update_journal_entry(
    db: Session,
    user_id: UUID,
    entry_id: UUID,
    payload: JournalUpdate,
) -> JournalResponse:
    """Update fields on an owned journal entry."""
    entry = _get_owned_entry(db, user_id, entry_id)

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return _to_journal_response(entry)

    for field, value in updates.items():
        setattr(entry, field, value)
    entry.updated_at = datetime.now(timezone.utc)

    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _to_journal_response(entry)


def delete_journal_entry(db: Session, user_id: UUID, entry_id: UUID) -> UUID:
    """Delete an owned journal entry."""
    entry = _get_owned_entry(db, user_id, entry_id)
    deleted_id = entry.id
    db.delete(entry)
    db.commit()
    return deleted_id
