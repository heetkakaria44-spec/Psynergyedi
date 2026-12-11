"""Shared date-filter parsing utilities for interaction services."""

from datetime import date, datetime, time, timezone
from typing import Optional


def parse_date_bound(value: Optional[str], is_end: bool = False) -> Optional[datetime]:
    """Parse an ISO-8601 date or datetime string into a UTC-aware datetime."""
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None

    # Date-only string (YYYY-MM-DD) expands to start or end of that UTC day.
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        parsed_date = date.fromisoformat(raw)
        bound_time = time.max if is_end else time.min
        return datetime.combine(parsed_date, bound_time, tzinfo=timezone.utc)

    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    parsed_dt = datetime.fromisoformat(normalized)
    if parsed_dt.tzinfo is None:
        return parsed_dt.replace(tzinfo=timezone.utc)
    return parsed_dt.astimezone(timezone.utc)


def ensure_utc_iso(value: Optional[datetime]) -> Optional[datetime]:
    """Normalize naive datetimes from SQLite/drivers to UTC-aware datetimes."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
