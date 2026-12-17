"""Shared authentication, JWT, password, lockout, and role dependencies."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_ALGORITHM = "HS256"
_bearer_scheme = HTTPBearer(auto_error=False)


def get_jwt_secret() -> str:
    """Return JWT signing secret from environment."""
    return os.getenv("JWT_SECRET", "dev-secret-key-change-me")


def get_jwt_expire_hours() -> int:
    """Return JWT expiration duration in hours."""
    return int(os.getenv("JWT_EXPIRE_HOURS", "8"))


def get_login_max_attempts() -> int:
    """Return max consecutive failed login attempts before locking."""
    return int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))


def get_login_lock_minutes() -> int:
    """Return account lock duration in minutes."""
    return int(os.getenv("LOGIN_LOCK_MINUTES", "15"))


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def is_account_locked(locked_until: datetime | None, now: datetime | None = None) -> bool:
    """Return True if locked_until is still in the future."""
    if locked_until is None:
        return False
    current_time = _ensure_utc(now or datetime.now(timezone.utc))
    return _ensure_utc(locked_until) > current_time


def compute_login_failure_state(
    failed_attempts: int,
    was_locked: bool,
    max_attempts: int,
    lock_minutes: int,
    now: datetime | None = None,
) -> tuple[int, datetime | None, bool]:
    """Compute (new_failed_attempts, new_locked_until, just_locked) after a failed login."""
    current_time = _ensure_utc(now or datetime.now(timezone.utc))
    base_attempts = 0 if was_locked else max(0, failed_attempts)
    new_failed = base_attempts + 1
    if new_failed >= max_attempts:
        return new_failed, current_time + timedelta(minutes=lock_minutes), True
    return new_failed, None, False


def create_access_token(
    username: str,
    role: str,
    *,
    now: datetime | None = None,
) -> str:
    """Create a signed JWT token expiring after JWT_EXPIRE_HOURS."""
    issued_at = _ensure_utc(now or datetime.now(timezone.utc))
    expires_at = issued_at + timedelta(hours=get_jwt_expire_hours())
    payload = {
        "sub": username,
        "role": role,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT token, raising 401 on any error."""
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    username = payload.get("sub")
    role = payload.get("role")
    if not username or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    return {"username": username, "role": role}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict:
    """Extract and validate the authenticated user from Bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return decode_access_token(credentials.credentials)


def require_roles(*allowed_roles: str):
    """Return a FastAPI dependency that enforces one of allowed_roles."""

    def _role_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if allowed_roles and current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            )
        return current_user

    return _role_checker
