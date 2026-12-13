"""Reading and updating a topic's page. The rows themselves are created by the books domain."""

from __future__ import annotations

import sqlite3

from ..books.schemas import PartRef, TopicRef
from ..core import db
from .schemas import TopicPage

WORDS_PER_MINUTE = 220


def reading_minutes(content: str | None) -> int:
    if not content:
        return 0
    return max(1, round(len(content.split()) / WORDS_PER_MINUTE))


def _ref(row: sqlite3.Row | None) -> TopicRef | None:
    return TopicRef(id=row["id"], number=row["number"], title=row["title"]) if row else None


def get(topic_id: int) -> TopicPage | None:
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT t.*, b.status AS book_status,
                   p.position AS part_position, p.title AS part_title,
                   (SELECT COUNT(*) FROM topics x WHERE x.book_id = t.book_id) AS topic_count
            FROM topics t
            JOIN parts p ON p.id = t.part_id
            JOIN books b ON b.id = t.book_id
            WHERE t.id = ?
            """,
            (topic_id,),
        ).fetchone()
        if row is None:
            return None
        neighbour = "SELECT id, number, title FROM topics WHERE book_id = ? AND number = ?"
        prev = conn.execute(neighbour, (row["book_id"], row["number"] - 1)).fetchone()
        nxt = conn.execute(neighbour, (row["book_id"], row["number"] + 1)).fetchone()
    return TopicPage(
        id=row["id"],
        book_id=row["book_id"],
        book_status=row["book_status"],
        number=row["number"],
        title=row["title"],
        brief=row["brief"],
        content=row["content"],
        written_at=row["written_at"],
        read=row["read_at"] is not None,
        reading_minutes=reading_minutes(row["content"]),
        part=PartRef(id=row["part_id"], position=row["part_position"], title=row["part_title"]),
        topic_count=row["topic_count"],
        prev=_ref(prev),
        next=_ref(nxt),
    )


def save_page(topic_id: int, content: str) -> None:
    with db.connect() as conn:
        conn.execute(
            "UPDATE topics SET content = ?, written_at = ? WHERE id = ?",
            (content, db.now(), topic_id),
        )


def set_read(topic_id: int, read: bool) -> None:
    with db.connect() as conn:
        conn.execute(
            "UPDATE topics SET read_at = ? WHERE id = ?",
            (db.now() if read else None, topic_id),
        )
