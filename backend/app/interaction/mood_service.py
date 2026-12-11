"""Database-backed mood tracking service functions."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.database.models import MoodEntry
from app.interaction.schemas import MoodCreate, MoodResponse, MoodSummaryResponse
from app.interaction.time_utils import ensure_utc_iso, parse_date_bound


def _to_mood_response(entry: MoodEntry) -> MoodResponse:
    return MoodResponse(
        id=entry.id,
        user_id=entry.user_id,
        score=entry.score,
        emotion=entry.emotion,
        notes=entry.notes,
        sleep_hours=entry.sleep_hours,
        stress_level=entry.stress_level,
        created_at=ensure_utc_iso(entry.created_at) or datetime.now(timezone.utc),
    )


def create_mood_entry(db: Session, user_id: UUID, payload: MoodCreate) -> MoodResponse:
    """Persist a validated mood entry for the authenticated user."""
    now_utc = datetime.now(timezone.utc)
    latest_ts = (
        db.query(MoodEntry.created_at)
        .filter(MoodEntry.user_id == user_id)
        .order_by(MoodEntry.created_at.desc())
        .limit(1)
        .scalar()
    )
    if latest_ts is not None:
        latest_norm = ensure_utc_iso(latest_ts)
        if latest_norm is not None and latest_norm >= now_utc:
            now_utc = latest_norm + timedelta(microseconds=1)
    entry = MoodEntry(
        id=uuid4(),
        user_id=user_id,
        score=payload.score,
        emotion=payload.emotion,
        notes=payload.notes,
        sleep_hours=payload.sleep_hours,
        stress_level=payload.stress_level,
        created_at=now_utc,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _to_mood_response(entry)


def list_mood_entries(
    db: Session,
    user_id: UUID,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    order: Literal["asc", "desc"] = "desc",
    limit: Optional[int] = None,
    offset: int = 0,
) -> list[MoodResponse]:
    """Retrieve a user's mood entries with optional chronological date filtering."""
    query = db.query(MoodEntry).filter(MoodEntry.user_id == user_id)

    start_dt = parse_date_bound(start_date, is_end=False)
    end_dt = parse_date_bound(end_date, is_end=True)

    if start_dt is not None:
        query = query.filter(MoodEntry.created_at >= start_dt)
    if end_dt is not None:
        query = query.filter(MoodEntry.created_at <= end_dt)

    order_column = MoodEntry.created_at.asc() if order == "asc" else MoodEntry.created_at.desc()
    query = query.order_by(order_column)

    if offset > 0:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)

    entries = query.all()
    return [_to_mood_response(entry) for entry in entries]


def get_mood_summary(
    db: Session,
    user_id: UUID,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> MoodSummaryResponse:
    """Compute descriptive mood statistics using only valid non-null observations."""
    entries = list_mood_entries(
        db=db,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        order="desc",
    )

    total_entries = len(entries)
    if total_entries == 0:
        return MoodSummaryResponse(
            total_entries=0,
            average_mood=None,
            average_stress=None,
            average_sleep_hours=None,
            emotion_counts={},
            latest_entry=None,
        )

    mood_values = [item.score for item in entries if item.score is not None]
    stress_values = [item.stress_level for item in entries if item.stress_level is not None]
    sleep_values = [item.sleep_hours for item in entries if item.sleep_hours is not None]

    emotion_counts = dict(Counter(item.emotion for item in entries if item.emotion))

    return MoodSummaryResponse(
        total_entries=total_entries,
        average_mood=round(sum(mood_values) / len(mood_values), 2) if mood_values else None,
        average_stress=round(sum(stress_values) / len(stress_values), 2) if stress_values else None,
        average_sleep_hours=round(sum(sleep_values) / len(sleep_values), 2) if sleep_values else None,
        emotion_counts=emotion_counts,
        latest_entry=entries[0],
    )
