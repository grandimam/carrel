"""The library: the reader's shelf, where they left off, and their recent threads."""

from __future__ import annotations

from pydantic import BaseModel

from ..books.schemas import BookSummary, PartRef, TopicRef
from ..threads.schemas import ThreadSummary


class ContinueReading(BaseModel):
    book: BookSummary
    topic: TopicRef
    part: PartRef


class Totals(BaseModel):
    books: int
    topics: int
    threads: int


class Library(BaseModel):
    books: list[BookSummary]
    drafts: list[BookSummary]
    continue_reading: ContinueReading | None
    recent_threads: list[ThreadSummary]
    totals: Totals
