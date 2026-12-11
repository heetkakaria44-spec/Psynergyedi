"""Authenticated user profile, preferences, and account deletion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.contracts.schemas import (
    UserPreferenceSchema,
    UserProfileResponse,
    UserUpdateRequest,
)
from app.core.consent import get_user_preference
from app.core.security import get_current_user
from app.database.models import User, UserPreference
from app.database.session import get_db

router = APIRouter(prefix="/users", tags=["Users"])

_PREFERENCE_FIELDS = (
    "onboarding_completed",
    "preferred_name",
    "wellness_goals",
    "preferred_interventions",
    "memory_enabled",
    "journal_analysis_enabled",
    "external_ai_consent",
    "voice_processing_consent",
    "checkin_enabled",
    "checkin_preferences",
)


def _ensure_preference(db: Session, user: User) -> UserPreference:
    preference = get_user_preference(db, user.id)
    if preference is None:
        preference = UserPreference(user_id=user.id)
        db.add(preference)
        db.flush()
    return preference


def _build_profile_response(user: User, preference: UserPreference) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        onboarding_completed=preference.onboarding_completed,
        preferences=UserPreferenceSchema.model_validate(preference),
    )


@router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve authenticated user profile and preferences",
)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    preference = _ensure_preference(db, current_user)
    if preference in db.new:
        db.commit()
        db.refresh(preference)
    return _build_profile_response(current_user, preference)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update authenticated user profile and privacy/wellness preferences",
)
def update_me(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    preference = _ensure_preference(db, current_user)

    if payload.name is not None:
        current_user.name = payload.name

    # Merge top-level preference fields and optional nested `preferences` object
    for field_name in _PREFERENCE_FIELDS:
        top_value = getattr(payload, field_name)
        if top_value is not None:
            setattr(preference, field_name, top_value)

    if payload.preferences is not None:
        for field_name in _PREFERENCE_FIELDS:
            nested_value = getattr(payload.preferences, field_name)
            if nested_value is not None:
                setattr(preference, field_name, nested_value)

    db.add(current_user)
    db.add(preference)
    db.commit()
    db.refresh(current_user)
    db.refresh(preference)
    return _build_profile_response(current_user, preference)


@router.delete(
    "/me",
    status_code=status.HTTP_200_OK,
    summary="Delete the authenticated user account and all personal records",
)
def delete_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    db.delete(current_user)
    db.commit()
    return {"detail": "Account and personal records deleted successfully."}
