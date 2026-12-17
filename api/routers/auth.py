"""Authentication router (SCRUM-45)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import asyncpg
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, field_validator

try:
    from api.dependencies import (
        compute_login_failure_state,
        create_access_token,
        get_login_lock_minutes,
        get_login_max_attempts,
        is_account_locked,
        verify_password,
    )
except ImportError:  # running with /app as working directory
    from dependencies import (
        compute_login_failure_state,
        create_access_token,
        get_login_lock_minutes,
        get_login_max_attempts,
        is_account_locked,
        verify_password,
    )

logger = logging.getLogger("warehouse.api.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    """Payload for POST /auth/login."""

    username: str
    password: str

    @field_validator("username", "password")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Field must not be empty")
        return value


@router.post("/login")
async def login(body: LoginRequest, request: Request):
    """Authenticate user with bcrypt, issue JWT, and enforce account lockout."""
    db_pool = request.app.state.db_pool
    now = datetime.now(timezone.utc)

    try:
        async with db_pool.acquire() as conn:
            user = await conn.fetchrow(
                """
                SELECT user_id, username, password_hash, role, failed_attempts, locked_until
                FROM users
                WHERE username = $1
                """,
                body.username,
            )

            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                )

            if is_account_locked(user["locked_until"], now):
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account locked",
                )

            if not verify_password(body.password, user["password_hash"]):
                new_failed, new_locked_until, just_locked = compute_login_failure_state(
                    failed_attempts=user["failed_attempts"],
                    was_locked=user["locked_until"] is not None,
                    max_attempts=get_login_max_attempts(),
                    lock_minutes=get_login_lock_minutes(),
                    now=now,
                )
                async with conn.transaction():
                    await conn.execute(
                        """
                        UPDATE users
                        SET failed_attempts = $1,
                            locked_until = $2,
                            updated_at = NOW()
                        WHERE user_id = $3
                        """,
                        new_failed,
                        new_locked_until,
                        user["user_id"],
                    )
                    if just_locked:
                        await conn.execute(
                            """
                            INSERT INTO audit_logs (username, action, target, detail)
                            VALUES ($1, 'ACCOUNT_LOCKED', $2, $3)
                            """,
                            user["username"],
                            user["username"],
                            f"Locked after {new_failed} consecutive failed login attempts",
                        )

                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                )

            await conn.execute(
                """
                UPDATE users
                SET failed_attempts = 0,
                    locked_until = NULL,
                    updated_at = NOW()
                WHERE user_id = $1
                """,
                user["user_id"],
            )
    except HTTPException:
        raise
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        logger.exception("Database error during login for username=%s", body.username)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unavailable",
        )

    token = create_access_token(user["username"], user["role"], now=now)
    return {"token": token, "role": user["role"]}
