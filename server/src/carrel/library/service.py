"""Assembles the library view from the books, topics and threads domains."""

from __future__ import annotations

from ..books import store as books
from ..books.schemas import TopicRef
from ..threads import store as threads
from ..topics import store as topics
from .schemas import ContinueReading, Library, Totals

RECENT_THREADS = 5


def _continue_reading() -> ContinueReading | None:
    for book in books.list_active():  # most recently opened first
        if book.last_topic_id is None:
            continue
        topic = topics.get(book.last_topic_id)
        if topic is not None:
            return ContinueReading(
                book=book,
                topic=TopicRef(id=topic.id, number=topic.number, title=topic.title),
                part=topic.part,
            )
    return None


def library() -> Library:
    shelf = books.list_active()
    return Library(
        books=shelf,
        drafts=books.list_drafts(),
        continue_reading=_continue_reading(),
        recent_threads=threads.list_recent(RECENT_THREADS),
        totals=Totals(
            books=len(shelf),
            topics=sum(b.topic_count for b in shelf),
            threads=threads.count_active(),
        ),
    )
