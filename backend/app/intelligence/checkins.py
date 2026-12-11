"""Optional wellness check-in helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

VALID_FREQUENCIES = ("daily", "every_other_day", "weekly", "as_needed")


def compute_next_checkin_suggestion(
    last_checkin_at: datetime | None,
    enabled: bool,
    frequency: str = "daily",
) -> dict[str, Any]:
    """Compute an optional in-app next check-in suggestion without claiming notifications."""
    if not enabled:
        return {
            "enabled": False,
            "frequency": frequency,
            "suggested_next_at": None,
            "due_now": False,
        }

    now = datetime.now(timezone.utc)
    if last_checkin_at is None:
        return {
            "enabled": True,
            "frequency": frequency,
            "suggested_next_at": now.isoformat(),
            "due_now": True,
        }

    ts = last_checkin_at if last_checkin_at.tzinfo else last_checkin_at.replace(tzinfo=timezone.utc)
    deltas = {
        "daily": timedelta(days=1),
        "every_other_day": timedelta(days=2),
        "weekly": timedelta(days=7),
        "as_needed": timedelta(days=0),
    }
    delta = deltas.get(frequency, timedelta(days=1))
    if frequency == "as_needed":
        return {
            "enabled": True,
            "frequency": frequency,
            "suggested_next_at": None,
            "due_now": False,
        }

    next_at = ts + delta
    return {
        "enabled": True,
        "frequency": frequency,
        "suggested_next_at": next_at.isoformat(),
        "due_now": now >= next_at,
    }
