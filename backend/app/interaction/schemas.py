"""Pydantic schemas for Mood, Journal, and Dashboard interaction endpoints."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_required_text(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    return cleaned


def _strip_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class MoodCreate(BaseModel):
    """Payload to record a user's mood check-in."""

    score: int = Field(..., ge=1, le=5, description="Mood score from 1 to 5")
    emotion: str = Field(..., min_length=1, max_length=64, description="Primary emotion label")
    notes: Optional[str] = Field(default=None, max_length=2000)
    sleep_hours: Optional[float] = Field(default=None, ge=0, le=24)
    stress_level: Optional[int] = Field(default=None, ge=1, le=5)

    @field_validator("emotion")
    @classmethod
    def validate_emotion(cls, value: str) -> str:
        return _strip_required_text(value, "emotion").lower()

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: Optional[str]) -> Optional[str]:
        return _strip_optional_text(value)


class MoodResponse(BaseModel):
    """Serialized mood entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    score: int
    emotion: str
    notes: Optional[str] = None
    sleep_hours: Optional[float] = None
    stress_level: Optional[int] = None
    created_at: datetime


class MoodSummaryResponse(BaseModel):
    """Descriptive statistics across a user's mood records."""

    total_entries: int
    average_mood: Optional[float] = None
    average_stress: Optional[float] = None
    average_sleep_hours: Optional[float] = None
    emotion_counts: dict[str, int] = Field(default_factory=dict)
    latest_entry: Optional[MoodResponse] = None


class JournalCreate(BaseModel):
    """Payload to create a private journal entry."""

    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=20000)
    emotion: Optional[str] = Field(default=None, max_length=64)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _strip_required_text(value, "title")

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _strip_required_text(value, "content")

    @field_validator("emotion")
    @classmethod
    def validate_emotion(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _strip_optional_text(value)
        return cleaned.lower() if cleaned else None


class JournalUpdate(BaseModel):
    """Payload to update an existing journal entry."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    content: Optional[str] = Field(default=None, min_length=1, max_length=20000)
    emotion: Optional[str] = Field(default=None, max_length=64)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _strip_required_text(value, "title")

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _strip_required_text(value, "content")

    @field_validator("emotion")
    @classmethod
    def validate_emotion(cls, value: Optional[str]) -> Optional[str]:
        cleaned = _strip_optional_text(value)
        return cleaned.lower() if cleaned else None


class JournalResponse(BaseModel):
    """Serialized journal entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    content: str
    emotion: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class JournalDeleteResponse(BaseModel):
    """Confirmation payload after deleting a journal entry."""

    detail: str
    id: UUID


class DashboardUserSummary(BaseModel):
    """Minimal authenticated user identity for dashboard greetings."""

    id: Optional[UUID] = None
    name: str
    preferred_name: Optional[str] = None


class DashboardResponse(BaseModel):
    """Aggregated user-scoped wellness dashboard response."""

    user: DashboardUserSummary
    mood_summary: MoodSummaryResponse
    mood_history: list[MoodResponse] = Field(default_factory=list)
    weekly_insights: list[dict[str, Any]] = Field(default_factory=list)
    recent_journal_entries: list[dict[str, Any]] = Field(default_factory=list)
    recent_assessments: list[dict[str, Any]] = Field(default_factory=list)
    recommendations: list[dict[str, Any]] = Field(default_factory=list)
    checkin_status: dict[str, Any] = Field(default_factory=dict)
