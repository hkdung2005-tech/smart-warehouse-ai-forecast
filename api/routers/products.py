"""Products router (SCRUM-46)."""

from fastapi import APIRouter

router = APIRouter(prefix="/products", tags=["products"])
