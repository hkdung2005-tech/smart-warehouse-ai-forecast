"""Stock movements router (SCRUM-47)."""

from fastapi import APIRouter

router = APIRouter(prefix="/stock", tags=["stock"])
