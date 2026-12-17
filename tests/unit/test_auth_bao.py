"""Unit tests for authentication, JWT, lockout, and role dependency (SCRUM-45 - Bao)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from api.dependencies import (
    JWT_ALGORITHM,
    compute_login_failure_state,
    create_access_token,
    decode_access_token,
    get_jwt_secret,
    is_account_locked,
    require_roles,
    verify_password,
)
from api.routers.auth import router as auth_router


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeConnection:
    def __init__(self, user_record: dict | None):
        self.user_record = user_record
        self.executed: list[tuple[str, tuple]] = []

    def transaction(self):
        return _FakeTransaction()

    async def fetchrow(self, query: str, *args):
        return self.user_record

    async def execute(self, query: str, *args):
        self.executed.append((query.strip(), args))


class _FakePool:
    def __init__(self, conn: _FakeConnection):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _build_test_app(conn: _FakeConnection) -> FastAPI:
    test_app = FastAPI()
    test_app.state.db_pool = _FakePool(conn)
    test_app.include_router(auth_router)

    @test_app.get("/manager-only")
    async def manager_only(user: dict = Depends(require_roles("QUAN_LY"))):
        return user

    return test_app


def test_lockout_attempt_4_does_not_lock():
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    new_failed, locked_until, just_locked = compute_login_failure_state(
        failed_attempts=3,
        was_locked=False,
        max_attempts=5,
        lock_minutes=15,
        now=now,
    )
    assert new_failed == 4
    assert locked_until is None
    assert just_locked is False


def test_lockout_attempt_5_locks_for_configured_minutes():
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    new_failed, locked_until, just_locked = compute_login_failure_state(
        failed_attempts=4,
        was_locked=False,
        max_attempts=5,
        lock_minutes=15,
        now=now,
    )
    assert new_failed == 5
    assert locked_until == now + timedelta(minutes=15)
    assert just_locked is True
    assert is_account_locked(locked_until, now + timedelta(minutes=14)) is True
    assert is_account_locked(locked_until, now + timedelta(minutes=15)) is False


def test_lockout_restarts_from_one_after_lock_expires():
    now = datetime(2026, 12, 17, 12, 30, tzinfo=timezone.utc)
    new_failed, locked_until, just_locked = compute_login_failure_state(
        failed_attempts=5,
        was_locked=True,
        max_attempts=5,
        lock_minutes=15,
        now=now,
    )
    assert new_failed == 1
    assert locked_until is None
    assert just_locked is False


def test_jwt_expiration_follows_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    monkeypatch.setenv("JWT_EXPIRE_HOURS", "2")
    now = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)

    token = create_access_token("manager1", "QUAN_LY", now=now)
    payload = jwt.decode(
        token,
        get_jwt_secret(),
        algorithms=[JWT_ALGORITHM],
        options={"verify_exp": False},
    )
    assert payload["sub"] == "manager1"
    assert payload["role"] == "QUAN_LY"
    assert payload["exp"] - payload["iat"] == 2 * 3600


def test_decode_expired_token_raises_401(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    monkeypatch.setenv("JWT_EXPIRE_HOURS", "1")
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    expired_token = create_access_token("manager1", "QUAN_LY", now=past)

    with pytest.raises(Exception) as exc_info:
        decode_access_token(expired_token)
    assert exc_info.value.status_code == 401


def test_require_roles_dependency_enforces_401_and_403(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    client = TestClient(_build_test_app(_FakeConnection(None)))

    assert client.get("/manager-only").status_code == 401

    staff_token = create_access_token("staff1", "NHAN_VIEN")
    res_403 = client.get(
        "/manager-only",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert res_403.status_code == 403

    manager_token = create_access_token("manager1", "QUAN_LY")
    res_200 = client.get(
        "/manager-only",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert res_200.status_code == 200
    assert res_200.json() == {"username": "manager1", "role": "QUAN_LY"}


def test_login_endpoint_success_resets_counter(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    pw_hash = bcrypt.hashpw(b"Manager@123", bcrypt.gensalt()).decode("utf-8")
    assert verify_password("Manager@123", pw_hash) is True

    conn = _FakeConnection(
        {
            "user_id": 1,
            "username": "manager1",
            "password_hash": pw_hash,
            "role": "QUAN_LY",
            "failed_attempts": 3,
            "locked_until": None,
        }
    )
    client = TestClient(_build_test_app(conn))
    res = client.post("/auth/login", json={"username": "manager1", "password": "Manager@123"})

    assert res.status_code == 200
    body = res.json()
    assert body["role"] == "QUAN_LY"
    assert "token" in body
    assert any("SET failed_attempts = 0" in sql for sql, _ in conn.executed)


def test_login_endpoint_fifth_failure_returns_401_and_logs_lock(monkeypatch):
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "5")
    monkeypatch.setenv("LOGIN_LOCK_MINUTES", "15")
    pw_hash = bcrypt.hashpw(b"Locktest@123", bcrypt.gensalt()).decode("utf-8")

    conn = _FakeConnection(
        {
            "user_id": 3,
            "username": "locktest",
            "password_hash": pw_hash,
            "role": "NHAN_VIEN",
            "failed_attempts": 4,
            "locked_until": None,
        }
    )
    client = TestClient(_build_test_app(conn))
    res = client.post("/auth/login", json={"username": "locktest", "password": "wrong"})

    assert res.status_code == 401
    assert res.json() == {"detail": "Invalid credentials"}
    assert any("INSERT INTO audit_logs" in sql for sql, _ in conn.executed)


def test_login_endpoint_locked_account_returns_423_even_with_valid_password():
    pw_hash = bcrypt.hashpw(b"Locktest@123", bcrypt.gensalt()).decode("utf-8")
    conn = _FakeConnection(
        {
            "user_id": 3,
            "username": "locktest",
            "password_hash": pw_hash,
            "role": "NHAN_VIEN",
            "failed_attempts": 5,
            "locked_until": datetime.now(timezone.utc) + timedelta(minutes=10),
        }
    )
    client = TestClient(_build_test_app(conn))
    res = client.post("/auth/login", json={"username": "locktest", "password": "Locktest@123"})

    assert res.status_code == 423
    assert res.json() == {"detail": "Account locked"}
