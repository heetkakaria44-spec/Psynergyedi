"""Password hashing, JWT lifecycle, and user authentication dependencies."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ValidationAppError
from app.database.models import User
from app.database.session import get_db

_password_hash = PasswordHash((Argon2Hasher(),))
_bearer_scheme = HTTPBearer(auto_error=False)


def validate_password_strength(password: str) -> None:
    """Enforce baseline password policy without logging password values."""
    if not isinstance(password, str) or not password.strip():
        raise ValidationAppError("Password must not be empty.")
    if len(password) < 8:
        raise ValidationAppError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValidationAppError("Password must not exceed 128 characters.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    validate_password_strength(password)
    return _password_hash.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hash.verify(plain_password, password_hash)
    except Exception:
        return False


def normalise_email(email: str) -> str:
    """Normalise an email address for consistent lookup and uniqueness."""
    return email.strip().lower()


def create_access_token(
    subject: str | uuid.UUID,
    expires_delta: timedelta | None = None,
    additional_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token with issued-at and expiration claims."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
        "type": "access",
    }
    if additional_claims:
        payload.update(additional_claims)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat"]},
        )
    except InvalidTokenError as exc:
        raise AuthenticationError("Invalid or expired authentication token.") from exc

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid authentication token type.")
    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Canonical authentication dependency returning the active authenticated User."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Missing authentication credentials.")

    if credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Unsupported authentication scheme.")

    payload = decode_access_token(credentials.credentials)
    subject = payload.get("sub")
    if not subject:
        raise AuthenticationError("Invalid authentication token subject.")

    try:
        user_uuid = uuid.UUID(str(subject))
    except ValueError as exc:
        raise AuthenticationError("Invalid authentication token subject.") from exc

    user = db.get(User, user_uuid)
    if user is None or not user.is_active:
        raise AuthenticationError("Authenticated user account is unavailable or inactive.")

    return user
