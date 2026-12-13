"""Topics: one page of a book, written the first time it's opened, then read and discussed."""

from __future__ import annotations

from pydantic import BaseModel

from ..books.schemas import PartRef, TopicRef
from ..threads.schemas import ThreadSummary


class ReadIn(BaseModel):
    read: bool


class TopicPage(BaseModel):
    id: int
    book_id: int
    book_status: str
    number: int
    title: str
    brief: str
    content: str | None
    written_at: str | None
    read: bool
    reading_minutes: int
    part: PartRef
    topic_count: int
    prev: TopicRef | None
    next: TopicRef | None


class TopicDetail(TopicPage):
    threads: list[ThreadSummary]
    writing: bool  # the page is being written right now
