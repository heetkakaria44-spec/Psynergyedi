"""Canonical Pydantic schemas shared across backend routers and team members."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class UTCBaseModel(BaseModel):
    """Base schema serialising all datetimes as ISO-8601 UTC."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )


class UserPublic(UTCBaseModel):
    id: uuid.UUID
    name: str
    email: EmailStr


class RegisterRequest(UTCBaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank.")
        return cleaned


class LoginRequest(UTCBaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class AuthenticationResponse(UTCBaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class UserPreferenceSchema(UTCBaseModel):
    onboarding_completed: bool = False
    preferred_name: str | None = None
    wellness_goals: list[str] = Field(default_factory=list)
    preferred_interventions: list[str] = Field(default_factory=list)
    memory_enabled: bool = False
    journal_analysis_enabled: bool = False
    external_ai_consent: bool = False
    voice_processing_consent: bool = False
    checkin_enabled: bool = False
    checkin_preferences: dict[str, Any] = Field(default_factory=dict)


class UserPreferenceUpdate(UTCBaseModel):
    onboarding_completed: bool | None = None
    preferred_name: str | None = Field(default=None, max_length=120)
    wellness_goals: list[str] | None = None
    preferred_interventions: list[str] | None = None
    memory_enabled: bool | None = None
    journal_analysis_enabled: bool | None = None
    external_ai_consent: bool | None = None
    voice_processing_consent: bool | None = None
    checkin_enabled: bool | None = None
    checkin_preferences: dict[str, Any] | None = None


class UserUpdateRequest(UTCBaseModel):
    """Supports both top-level preference fields and nested `preferences` for PATCH /users/me."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    onboarding_completed: bool | None = None
    preferred_name: str | None = Field(default=None, max_length=120)
    wellness_goals: list[str] | None = None
    preferred_interventions: list[str] | None = None
    memory_enabled: bool | None = None
    journal_analysis_enabled: bool | None = None
    external_ai_consent: bool | None = None
    voice_processing_consent: bool | None = None
    checkin_enabled: bool | None = None
    checkin_preferences: dict[str, Any] | None = None
    preferences: UserPreferenceUpdate | None = None

    @field_validator("name")
    @classmethod
    def _clean_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank.")
        return cleaned


class UserProfileResponse(UTCBaseModel):
    id: uuid.UUID
    name: str
    email: EmailStr
    is_active: bool
    created_at: datetime
    updated_at: datetime
    onboarding_completed: bool = False
    preferences: UserPreferenceSchema

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def _utc_timestamps(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class UserContext(UTCBaseModel):
    user_id: uuid.UUID
    name: str
    preferred_name: str | None = None
    wellness_goals: list[str] = Field(default_factory=list)
    preferred_interventions: list[str] = Field(default_factory=list)
    consent: dict[str, bool] = Field(default_factory=dict)
    recent_mood_count: int = 0
    recent_assessment_count: int = 0
    recent_journal_count: int = 0


class RetrievedDocument(UTCBaseModel):
    document_id: str | None = None
    title: str
    source: str
    source_url: str | None = None
    category: str | None = None
    excerpt: str | None = None
    score: float | None = None


class RecommendationResult(UTCBaseModel):
    id: str
    title: str
    description: str
    category: str
    duration_minutes: int | None = None
    reason: str
    intervention_id: str | None = None


class SafetyResult(UTCBaseModel):
    level: str = "low"
    requires_support: bool = False
    recommended_route: str = "standard"
    signals: list[str] = Field(default_factory=list)


class AgentExecutionResult(UTCBaseModel):
    agent: str
    success: bool
    available: bool = True
    error: str | None = None
    output: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(UTCBaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    session_id: uuid.UUID | None = None
    request_context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("message")
    @classmethod
    def _validate_message_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message must not be empty.")
        return cleaned


class ChatResponse(UTCBaseModel):
    session_id: uuid.UUID
    message_id: uuid.UUID
    response: str
    emotion: str | None = None
    agents_used: list[str] = Field(default_factory=list)
    safety: SafetyResult
    recommendations: list[RecommendationResult] = Field(default_factory=list)
    timestamp: datetime
    sources: list[RetrievedDocument] = Field(default_factory=list)
    fallback_used: bool = False
    persisted: bool = True
    service_status: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timestamp", mode="before")
    @classmethod
    def _utc_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class SessionSummary(UTCBaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def _utc_timestamps(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class SessionListResponse(UTCBaseModel):
    sessions: list[SessionSummary]
    total: int


class SessionMessageItem(UTCBaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    emotion: str | None = None
    agents_used: list[str] = Field(default_factory=list)
    safety_level: str | None = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def _utc_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class SessionDetailResponse(UTCBaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[SessionMessageItem]

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def _utc_timestamps(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class HealthResponse(UTCBaseModel):
    status: str
    app_name: str
    app_env: str
    database_connected: bool
    database_error: str | None = None
    ai_available: bool
    voice_available: bool
    intelligence_available: bool
    interaction_available: bool
    registered_routers: list[str] = Field(default_factory=list)
    unavailable_modules: dict[str, str] = Field(default_factory=dict)
    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def _utc_timestamp(cls, value: datetime) -> datetime:
        return _ensure_utc(value)
