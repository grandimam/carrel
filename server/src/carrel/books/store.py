"""Persistence for books, their sources and their outline (parts and topics).

The books domain creates topic rows when it saves an outline; the topics
domain later fills in each topic's page and read state.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from ..core import db
from .schemas import (
    Build,
    BookDetail,
    BookInputs,
    BookSummary,
    OutlinePart,
    PartOut,
    SourceIn,
    SourceOut,
    TopicOut,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id            INTEGER PRIMARY KEY,
    number        INTEGER,                       -- shelf number, set when the book is added
    status        TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active')),
    title         TEXT NOT NULL DEFAULT '',
    description   TEXT NOT NULL DEFAULT '',
    area          TEXT NOT NULL,
    goal          TEXT NOT NULL DEFAULT '',
    known         TEXT NOT NULL DEFAULT '',
    depth         TEXT NOT NULL DEFAULT 'standard' CHECK (depth IN ('overview', 'standard', 'deep')),
    search_web    INTEGER NOT NULL DEFAULT 1,
    build         TEXT,                          -- JSON progress of the draft's build
    last_topic_id INTEGER,
    opened_at     TEXT,
    created_at    TEXT NOT NULL,
    published_at  TEXT
);

CREATE TABLE IF NOT EXISTS sources (
    id       INTEGER PRIMARY KEY,
    book_id  INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    origin   TEXT NOT NULL DEFAULT 'user' CHECK (origin IN ('user', 'found')),
    kind     TEXT NOT NULL,
    title    TEXT NOT NULL,
    author   TEXT NOT NULL DEFAULT '',
    url      TEXT NOT NULL DEFAULT '',
    toc      TEXT NOT NULL DEFAULT '',             -- its table of contents, one title per line
    text     TEXT NOT NULL DEFAULT ''              -- a notes file's contents
);

CREATE TABLE IF NOT EXISTS parts (
    id       INTEGER PRIMARY KEY,
    book_id  INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    title    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS topics (
    id         INTEGER PRIMARY KEY,
    book_id    INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    part_id    INTEGER NOT NULL REFERENCES parts(id) ON DELETE CASCADE,
    number     INTEGER NOT NULL,
    title      TEXT NOT NULL,
    brief      TEXT NOT NULL DEFAULT '',
    content    TEXT,
    written_at TEXT,
    read_at    TEXT
);

CREATE INDEX IF NOT EXISTS sources_book ON sources(book_id, position);
CREATE INDEX IF NOT EXISTS parts_book ON parts(book_id, position);
CREATE INDEX IF NOT EXISTS topics_book ON topics(book_id, number);
"""

# Thread counts come from the threads domain's table; a read-only join.
_SUMMARY = """
SELECT b.*,
       COALESCE(b.number, (SELECT COALESCE(MAX(number), 0) + 1 FROM books WHERE status = 'active')) AS shelf_number,
       json_extract(b.build, '$.state') AS build_state,
       (SELECT COUNT(*) FROM topics t WHERE t.book_id = b.id) AS topic_count,
       (SELECT COUNT(*) FROM topics t WHERE t.book_id = b.id AND t.read_at IS NOT NULL) AS read_count,
       (SELECT COUNT(*) FROM threads h JOIN topics t ON t.id = h.topic_id WHERE t.book_id = b.id) AS thread_count
FROM books b
"""


@dataclass(frozen=True)
class SourceRow:
    """A source with everything a build needs: its table of contents or text."""

    id: int
    origin: str
    kind: str
    title: str
    author: str
    url: str
    toc: list[str]
    text: str


def _summary(row: sqlite3.Row) -> BookSummary:
    return BookSummary(
        id=row["id"],
        number=row["shelf_number"],
        status=row["status"],
        title=row["title"],
        description=row["description"],
        area=row["area"],
        topic_count=row["topic_count"],
        read_count=row["read_count"],
        thread_count=row["thread_count"],
        last_topic_id=row["last_topic_id"],
        opened_at=row["opened_at"],
        created_at=row["created_at"],
        build_state=row["build_state"],
    )


def _source_row(row: sqlite3.Row) -> SourceRow:
    return SourceRow(
        id=row["id"],
        origin=row["origin"],
        kind=row["kind"],
        title=row["title"],
        author=row["author"],
        url=row["url"],
        toc=[line for line in row["toc"].splitlines() if line.strip()],
        text=row["text"],
    )


# ---- reads ------------------------------------------------------------------


def list_active() -> list[BookSummary]:
    """Books on the shelf, most recently opened first."""
    with db.connect() as conn:
        rows = conn.execute(
            _SUMMARY + " WHERE b.status = 'active'"
            " ORDER BY b.opened_at IS NULL, b.opened_at DESC, b.number DESC"
        ).fetchall()
    return [_summary(row) for row in rows]


def list_drafts() -> list[BookSummary]:
    """Drafts still being built or waiting for review, newest first."""
    with db.connect() as conn:
        rows = conn.execute(_SUMMARY + " WHERE b.status = 'draft' ORDER BY b.created_at DESC, b.id DESC").fetchall()
    return [_summary(row) for row in rows]


def get_summary(book_id: int) -> BookSummary | None:
    with db.connect() as conn:
        row = conn.execute(_SUMMARY + " WHERE b.id = ?", (book_id,)).fetchone()
    return _summary(row) if row else None


def sources(book_id: int) -> list[SourceRow]:
    """The reader's sources first, in the order given, then those found for them."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sources WHERE book_id = ? ORDER BY origin = 'found', position", (book_id,)
        ).fetchall()
    return [_source_row(row) for row in rows]


def get(book_id: int) -> BookDetail | None:
    with db.connect() as conn:
        row = conn.execute(_SUMMARY + " WHERE b.id = ?", (book_id,)).fetchone()
        if row is None:
            return None
        parts = conn.execute(
            "SELECT id, position, title FROM parts WHERE book_id = ? ORDER BY position", (book_id,)
        ).fetchall()
        topics = conn.execute(
            """
            SELECT t.id, t.part_id, t.number, t.title, t.brief,
                   t.content IS NOT NULL AS written, t.read_at IS NOT NULL AS read,
                   (SELECT COUNT(*) FROM threads h WHERE h.topic_id = t.id) AS thread_count
            FROM topics t WHERE t.book_id = ? ORDER BY t.number
            """,
            (book_id,),
        ).fetchall()

    by_part: dict[int, list[TopicOut]] = {p["id"]: [] for p in parts}
    for t in topics:
        by_part[t["part_id"]].append(
            TopicOut(
                id=t["id"],
                part_id=t["part_id"],
                number=t["number"],
                title=t["title"],
                brief=t["brief"],
                written=bool(t["written"]),
                read=bool(t["read"]),
                thread_count=t["thread_count"],
            )
        )
    summary = _summary(row)
    return BookDetail(
        **summary.model_dump(),
        goal=row["goal"],
        known=row["known"],
        depth=row["depth"],
        search_web=bool(row["search_web"]),
        sources=[
            SourceOut(
                id=s.id,
                origin=s.origin,  # type: ignore[arg-type]
                kind=s.kind,  # type: ignore[arg-type]
                title=s.title,
                author=s.author,
                url=s.url,
                contents_count=len(s.toc),
            )
            for s in sources(book_id)
        ],
        parts=[
            PartOut(id=p["id"], position=p["position"], title=p["title"], topics=by_part[p["id"]])
            for p in parts
        ],
        build=Build.model_validate_json(row["build"]) if row["build"] else None,
    )


def inputs(book_id: int) -> BookInputs | None:
    """What the reader asked for, as they gave it."""
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        return None
    own = [s for s in sources(book_id) if s.origin == "user"]
    return BookInputs(
        area=row["area"],
        goal=row["goal"],
        known=row["known"],
        depth=row["depth"],
        search_web=bool(row["search_web"]),
        sources=[SourceIn(kind=s.kind, title=s.title, url=s.url, text=s.text) for s in own],  # type: ignore[arg-type]
    )


# ---- writes -----------------------------------------------------------------


def _write_inputs(conn: sqlite3.Connection, book_id: int, inputs: BookInputs) -> None:
    conn.execute(
        "UPDATE books SET area = ?, goal = ?, known = ?, depth = ?, search_web = ? WHERE id = ?",
        (
            inputs.area.strip(),
            inputs.goal.strip(),
            inputs.known.strip(),
            inputs.depth,
            int(inputs.search_web),
            book_id,
        ),
    )
    # A file sent back without its text (the client never holds it) keeps the text it had.
    kept = dict(
        conn.execute(
            "SELECT title, text FROM sources WHERE book_id = ? AND origin = 'user' AND kind = 'notes'", (book_id,)
        ).fetchall()
    )
    # Sources found for the old inputs go too: a new build looks again.
    conn.execute("DELETE FROM sources WHERE book_id = ?", (book_id,))
    conn.executemany(
        "INSERT INTO sources (book_id, position, origin, kind, title, url, text) VALUES (?, ?, 'user', ?, ?, ?, ?)",
        [
            (book_id, i, s.kind, s.title.strip(), s.url.strip(), s.text or kept.get(s.title, ""))
            for i, s in enumerate(inputs.sources)
        ],
    )


def _write_outline(
    conn: sqlite3.Connection, book_id: int, title: str, description: str, parts: Sequence[OutlinePart]
) -> None:
    conn.execute(
        "UPDATE books SET title = ?, description = ? WHERE id = ?",
        (title.strip(), description.strip(), book_id),
    )
    conn.execute("DELETE FROM parts WHERE book_id = ?", (book_id,))  # cascades to topics
    number = 0
    for position, part in enumerate(parts, start=1):
        part_id = conn.execute(
            "INSERT INTO parts (book_id, position, title) VALUES (?, ?, ?)",
            (book_id, position, part.title.strip()),
        ).lastrowid
        for topic in part.topics:
            number += 1
            conn.execute(
                "INSERT INTO topics (book_id, part_id, number, title, brief) VALUES (?, ?, ?, ?, ?)",
                (book_id, part_id, number, topic.title.strip(), topic.brief.strip()),
            )


def create_draft(inputs: BookInputs, build: Build | None = None) -> int:
    with db.connect() as conn:
        book_id = conn.execute(
            "INSERT INTO books (area, created_at, build) VALUES (?, ?, ?)",
            (inputs.area.strip(), db.now(), build.model_dump_json() if build else None),
        ).lastrowid
        assert book_id is not None
        _write_inputs(conn, book_id, inputs)
    return book_id


def restart_draft(book_id: int, inputs: BookInputs, build: Build) -> None:
    """New inputs for a draft: its sources and outline are built again."""
    with db.connect() as conn:
        _write_inputs(conn, book_id, inputs)
        _write_outline(conn, book_id, "", "", [])
        conn.execute("UPDATE books SET build = ? WHERE id = ?", (build.model_dump_json(), book_id))


def set_build(book_id: int, build: Build) -> None:
    with db.connect() as conn:
        conn.execute("UPDATE books SET build = ? WHERE id = ?", (build.model_dump_json(), book_id))


def fail_interrupted_builds() -> None:
    """At startup: builds that were running when the app closed won't finish."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, build FROM books WHERE json_extract(build, '$.state') = 'building'"
        ).fetchall()
        for row in rows:
            build = Build.model_validate_json(row["build"])
            build.state = "failed"
            build.error = "Carrel was closed before this draft finished. Propose it again."
            for stage in build.stages:
                if stage.state == "run":
                    stage.state = "wait"
            conn.execute("UPDATE books SET build = ? WHERE id = ?", (build.model_dump_json(), row["id"]))


def add_found_sources(book_id: int, found: Sequence[tuple[str, str, str, str]]) -> None:
    """Record sources found for the reader: (kind, title, author, url)."""
    with db.connect() as conn:
        start = conn.execute("SELECT COUNT(*) FROM sources WHERE book_id = ?", (book_id,)).fetchone()[0]
        conn.executemany(
            "INSERT INTO sources (book_id, position, origin, kind, title, author, url) VALUES (?, ?, 'found', ?, ?, ?, ?)",
            [(book_id, start + i, *source) for i, source in enumerate(found)],
        )


def set_tocs(tocs: dict[int, list[str]]) -> None:
    """Save tables of contents by source id."""
    with db.connect() as conn:
        conn.executemany(
            "UPDATE sources SET toc = ? WHERE id = ?",
            [("\n".join(t.strip() for t in titles if t.strip()), source_id) for source_id, titles in tocs.items()],
        )


def replace_outline(book_id: int, title: str, description: str, parts: Sequence[OutlinePart]) -> None:
    with db.connect() as conn:
        _write_outline(conn, book_id, title, description, parts)


def publish(book_id: int) -> None:
    """Put a draft on the shelf. Its topics are fixed from here on."""
    with db.connect() as conn:
        conn.execute(
            """
            UPDATE books
            SET status = 'active', published_at = ?, build = NULL,
                number = (SELECT COALESCE(MAX(number), 0) + 1 FROM books WHERE status = 'active')
            WHERE id = ? AND status = 'draft'
            """,
            (db.now(), book_id),
        )


def delete(book_id: int) -> bool:
    with db.connect() as conn:
        return conn.execute("DELETE FROM books WHERE id = ?", (book_id,)).rowcount > 0


def mark_opened(book_id: int, topic_id: int) -> None:
    """Remember where the reader is, for Continue reading."""
    with db.connect() as conn:
        conn.execute(
            "UPDATE books SET last_topic_id = ?, opened_at = ? WHERE id = ?",
            (topic_id, db.now(), book_id),
        )
