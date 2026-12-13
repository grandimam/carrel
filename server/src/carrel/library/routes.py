from __future__ import annotations

from fastapi import APIRouter

from . import service
from .schemas import Library

router = APIRouter(prefix="/api/library", tags=["library"])


@router.get("", response_model=Library)
async def get_library() -> Library:
    return service.library()
