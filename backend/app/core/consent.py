"""Backend-enforced consent evaluation helpers."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import UserPreference


@dataclass(frozen=True)
class ConsentSnapshot:
    """Immutable view of a user's current privacy and AI consent settings."""

    memory_enabled: bool = False
    journal_analysis_enabled: bool = False
    external_ai_consent: bool = False
    voice_processing_consent: bool = False
    checkin_enabled: bool = False

    @classmethod
    def from_preference(cls, preference: UserPreference | None) -> "ConsentSnapshot":
        if preference is None:
            return cls()
        return cls(
            memory_enabled=bool(preference.memory_enabled),
            journal_analysis_enabled=bool(preference.journal_analysis_enabled),
            external_ai_consent=bool(preference.external_ai_consent),
            voice_processing_consent=bool(preference.voice_processing_consent),
            checkin_enabled=bool(preference.checkin_enabled),
        )

    def to_dict(self) -> dict[str, bool]:
        return {
            "memory_enabled": self.memory_enabled,
            "journal_analysis_enabled": self.journal_analysis_enabled,
            "external_ai_consent": self.external_ai_consent,
            "voice_processing_consent": self.voice_processing_consent,
            "checkin_enabled": self.checkin_enabled,
        }


def get_user_preference(db: Session, user_id: uuid.UUID) -> UserPreference | None:
    """Load the UserPreference record for a user, if present."""
    stmt = select(UserPreference).where(UserPreference.user_id == user_id)
    return db.execute(stmt).scalar_one_or_none()


def get_user_consent(db: Session, user_id: uuid.UUID) -> ConsentSnapshot:
    """Return current consent flags; defaults all optional permissions to False."""
    preference = get_user_preference(db, user_id)
    return ConsentSnapshot.from_preference(preference)


def can_persist_conversation(consent: ConsentSnapshot) -> bool:
    return consent.memory_enabled


def can_read_conversation_history(consent: ConsentSnapshot) -> bool:
    return consent.memory_enabled


def can_analyse_journal(consent: ConsentSnapshot) -> bool:
    return consent.journal_analysis_enabled


def can_use_external_ai(consent: ConsentSnapshot) -> bool:
    return consent.external_ai_consent


def can_process_voice(consent: ConsentSnapshot) -> bool:
    return consent.voice_processing_consent


def can_run_checkins(consent: ConsentSnapshot) -> bool:
    return consent.checkin_enabled
