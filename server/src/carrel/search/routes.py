from __future__ import annotations

from fastapi import APIRouter, Query

from . import store
from .schemas import SearchResults

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("", response_model=SearchResults)
async def search(q: str = Query(default="", max_length=200)) -> SearchResults:
    return store.search(q)
