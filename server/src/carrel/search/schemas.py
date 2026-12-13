"""Search across books, topic pages and threads."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SearchHit(BaseModel):
    kind: Literal["book", "topic", "thread"]
    id: int
    book_id: int
    topic_id: int | None
    title: str
    context: str  # where it lives, e.g. "Agent platforms · 07"
    snippet: str


class SearchResults(BaseModel):
    books: list[SearchHit]
    topics: list[SearchHit]
    threads: list[SearchHit]
