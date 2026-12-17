"""Audit logs router (SCRUM-54)."""

from fastapi import APIRouter

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])
