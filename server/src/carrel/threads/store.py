"""Persistence for threads and their messages."""

from __future__ import annotations

import sqlite3

from ..core import db
from .schemas import MessageOut, ThreadDetail, ThreadSummary

SCHEMA = """
CREATE TABLE IF NOT EXISTS threads (
    id         INTEGER PRIMARY KEY,
    topic_id   INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    title      TEXT NOT NULL DEFAULT '',
    quote      TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY,
    thread_id  INTEGER NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS threads_topic ON threads(topic_id);
CREATE INDEX IF NOT EXISTS messages_thread ON messages(thread_id, id);
"""

_SUMMARY = """
SELECT h.id, h.title, h.quote, h.updated_at,
       t.id AS topic_id, t.number AS topic_number, t.title AS topic_title,
       b.id AS book_id, b.title AS book_title,
       (SELECT COUNT(*) FROM messages m WHERE m.thread_id = h.id) AS message_count
FROM threads h
JOIN topics t ON t.id = h.topic_id
JOIN books b ON b.id = t.book_id
"""

TITLE_LENGTH = 80


def _title(question: str) -> str:
    """A thread is named after its first question, cut to one line."""
    line = " ".join(question.split())
    return line if len(line) <= TITLE_LENGTH else line[: TITLE_LENGTH - 1].rstrip() + "…"


def _summary(row: sqlite3.Row) -> ThreadSummary:
    return ThreadSummary(**{key: row[key] for key in ThreadSummary.model_fields})


def _message(row: sqlite3.Row) -> MessageOut:
    return MessageOut(id=row["id"], role=row["role"], content=row["content"], created_at=row["created_at"])


def create(topic_id: int, quote: str, question: str) -> int:
    stamp = db.now()
    with db.connect() as conn:
        thread_id = conn.execute(
            "INSERT INTO threads (topic_id, title, quote, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (topic_id, _title(question), quote.strip(), stamp, stamp),
        ).lastrowid
        assert thread_id is not None
        conn.execute(
            "INSERT INTO messages (thread_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
            (thread_id, question.strip(), stamp),
        )
    return thread_id


def add_message(thread_id: int, role: str, content: str) -> MessageOut:
    stamp = db.now()
    with db.connect() as conn:
        message_id = conn.execute(
            "INSERT INTO messages (thread_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (thread_id, role, content.strip(), stamp),
        ).lastrowid
        conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (stamp, thread_id))
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    return _message(row)


def get(thread_id: int, *, pending: bool = False) -> ThreadDetail | None:
    with db.connect() as conn:
        row = conn.execute(_SUMMARY + " WHERE h.id = ?", (thread_id,)).fetchone()
        if row is None:
            return None
        messages = conn.execute(
            "SELECT * FROM messages WHERE thread_id = ? ORDER BY id", (thread_id,)
        ).fetchall()
    return ThreadDetail(
        **_summary(row).model_dump(), messages=[_message(m) for m in messages], pending=pending
    )


def list_for_topic(topic_id: int) -> list[ThreadSummary]:
    with db.connect() as conn:
        rows = conn.execute(_SUMMARY + " WHERE h.topic_id = ? ORDER BY h.id", (topic_id,)).fetchall()
    return [_summary(row) for row in rows]


def list_recent(limit: int | None = None) -> list[ThreadSummary]:
    query = _SUMMARY + " WHERE b.status = 'active' ORDER BY h.updated_at DESC, h.id DESC"
    params: tuple[int, ...] = ()
    if limit is not None:
        query += " LIMIT ?"
        params = (limit,)
    with db.connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_summary(row) for row in rows]


def count_active() -> int:
    with db.connect() as conn:
        return conn.execute(
            """
            SELECT COUNT(*) FROM threads h
            JOIN topics t ON t.id = h.topic_id JOIN books b ON b.id = t.book_id
            WHERE b.status = 'active'
            """
        ).fetchone()[0]


def delete(thread_id: int) -> bool:
    with db.connect() as conn:
        return conn.execute("DELETE FROM threads WHERE id = ?", (thread_id,)).rowcount > 0
