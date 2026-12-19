"""Audit logs router (SCRUM-54)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


def _format_ts(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


def _serialize_audit_log(row) -> dict:
    return {
        "id": row["id"],
        "user": row["username"],
        "action": row["action"],
        "target": row["target"],
        "created_at": _format_ts(row["created_at"]),
    }
