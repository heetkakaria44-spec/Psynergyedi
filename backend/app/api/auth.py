"""Authentication endpoints: registration and login."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.contracts.schemas import (
    AuthenticationResponse,
    LoginRequest,
    RegisterRequest,
    UserPublic,
)
from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError, RateLimitError
from app.core.security import (
    create_access_token,
    hash_password,
    normalise_email,
    verify_password,
)
from app.database.models import User, UserPreference
from app.database.session import get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])

_login_attempts: dict[str, deque[float]] = defaultdict(deque)
_rate_limit_lock = threading.Lock()


def _enforce_login_rate_limit(key: str) -> None:
    settings = get_settings()
    now = time.monotonic()
    window = float(settings.login_rate_limit_window_seconds)
    max_attempts = settings.login_rate_limit_max_attempts

    with _rate_limit_lock:
        bucket = _login_attempts[key]
        while bucket and (now - bucket[0]) > window:
            bucket.popleft()
        if len(bucket) >= max_attempts:
            raise RateLimitError("Too many login attempts. Please wait before trying again.")


def _record_failed_login(key: str) -> None:
    now = time.monotonic()
    with _rate_limit_lock:
        _login_attempts[key].append(now)


def _clear_failed_logins(key: str) -> None:
    with _rate_limit_lock:
        _login_attempts.pop(key, None)


def clear_login_rate_limits() -> None:
    """Reset in-memory login rate-limit state (used in tests)."""
    with _rate_limit_lock:
        _login_attempts.clear()


@router.post(
    "/register",
    response_model=AuthenticationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthenticationResponse:
    email = normalise_email(str(payload.email))

    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    password_hash = hash_password(payload.password)
    user = User(
        name=payload.name,
        email=email,
        password_hash=password_hash,
        is_active=True,
    )
    preference = UserPreference(
        user=user,
        onboarding_completed=False,
        memory_enabled=False,
        journal_analysis_enabled=False,
        external_ai_consent=False,
        voice_processing_consent=False,
        checkin_enabled=False,
    )

    try:
        db.add(user)
        db.add(preference)
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    token = create_access_token(subject=user.id)
    return AuthenticationResponse(
        access_token=token,
        token_type="bearer",
        user=UserPublic.model_validate(user),
    )


@router.post(
    "/login",
    response_model=AuthenticationResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT access token",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthenticationResponse:
    email = normalise_email(str(payload.email))
    client_host = request.client.host if request.client else "unknown"
    rate_key = f"{client_host}:{email}"

    _enforce_login_rate_limit(rate_key)

    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        _record_failed_login(rate_key)
        raise AuthenticationError("Invalid email or password.")

    if not user.is_active:
        _record_failed_login(rate_key)
        raise AuthenticationError("Invalid email or password.")

    _clear_failed_logins(rate_key)
    token = create_access_token(subject=user.id)
    return AuthenticationResponse(
        access_token=token,
        token_type="bearer",
        user=UserPublic.model_validate(user),
    )
