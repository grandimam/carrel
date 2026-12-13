"""Substring search over the reader's library. A local library is small enough for LIKE."""

from __future__ import annotations

from ..core import db
from .schemas import SearchHit, SearchResults

LIMIT = 8
RADIUS = 70


def snippet(text: str | None, query: str) -> str:
    """The words around the first match, on one line."""
    if not text:
        return ""
    flat = " ".join(text.split())
    at = flat.lower().find(query.lower())
    if at < 0:
        return flat[: RADIUS * 2] + ("…" if len(flat) > RADIUS * 2 else "")
    start, end = max(0, at - RADIUS), min(len(flat), at + len(query) + RADIUS)
    return ("…" if start else "") + flat[start:end] + ("…" if end < len(flat) else "")


def _topic_snippet(brief: str, content: str | None, query: str) -> str:
    """Show the page text where it matched; otherwise the topic's brief."""
    if content and query.lower() in content.lower():
        return snippet(content, query)
    return snippet(brief, query)


def search(query: str) -> SearchResults:
    query = query.strip()
    if not query:
        return SearchResults(books=[], topics=[], threads=[])
    pattern = db.like(query)
    with db.connect() as conn:
        book_rows = conn.execute(
            """
            SELECT id, number, title, description, area FROM books
            WHERE status = 'active'
              AND (title LIKE :q ESCAPE '\\' OR description LIKE :q ESCAPE '\\' OR area LIKE :q ESCAPE '\\')
            ORDER BY opened_at IS NULL, opened_at DESC LIMIT :limit
            """,
            {"q": pattern, "limit": LIMIT},
        ).fetchall()
        topic_rows = conn.execute(
            """
            SELECT t.id, t.book_id, t.number, t.title, t.brief, t.content, b.title AS book_title
            FROM topics t JOIN books b ON b.id = t.book_id
            WHERE b.status = 'active'
              AND (t.title LIKE :q ESCAPE '\\' OR t.brief LIKE :q ESCAPE '\\' OR t.content LIKE :q ESCAPE '\\')
            ORDER BY t.title LIKE :q ESCAPE '\\' DESC, b.opened_at DESC, t.number LIMIT :limit
            """,
            {"q": pattern, "limit": LIMIT},
        ).fetchall()
        thread_rows = conn.execute(
            """
            SELECT h.id, h.title, h.quote, t.id AS topic_id, t.number, b.id AS book_id, b.title AS book_title,
                   (SELECT m.content FROM messages m
                    WHERE m.thread_id = h.id AND m.content LIKE :q ESCAPE '\\' ORDER BY m.id LIMIT 1) AS hit
            FROM threads h JOIN topics t ON t.id = h.topic_id JOIN books b ON b.id = t.book_id
            WHERE b.status = 'active'
              AND (h.title LIKE :q ESCAPE '\\' OR h.quote LIKE :q ESCAPE '\\'
                   OR EXISTS (SELECT 1 FROM messages m WHERE m.thread_id = h.id AND m.content LIKE :q ESCAPE '\\'))
            ORDER BY h.updated_at DESC LIMIT :limit
            """,
            {"q": pattern, "limit": LIMIT},
        ).fetchall()

    return SearchResults(
        books=[
            SearchHit(
                kind="book", id=r["id"], book_id=r["id"], topic_id=None, title=r["title"],
                context=f"Book {r['number']:02d}", snippet=snippet(r["description"] or r["area"], query),
            )
            for r in book_rows
        ],
        topics=[
            SearchHit(
                kind="topic", id=r["id"], book_id=r["book_id"], topic_id=r["id"], title=r["title"],
                context=f"{r['book_title']} · {r['number']:02d}",
                snippet=_topic_snippet(r["brief"], r["content"], query),
            )
            for r in topic_rows
        ],
        threads=[
            SearchHit(
                kind="thread", id=r["id"], book_id=r["book_id"], topic_id=r["topic_id"], title=r["title"],
                context=f"{r['book_title']} · {r['number']:02d}",
                snippet=snippet(r["hit"] or r["quote"], query),
            )
            for r in thread_rows
        ],
    )
