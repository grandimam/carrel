"""SQLite storage shared by the domains.

Each domain owns the DDL for its tables (``SCHEMA`` in its ``store`` module) and
passes it to :func:`init` at startup. Connections are short-lived, one per
operation; WAL mode keeps readers unblocked while a page is being saved.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from .config import settings


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def init(schemas: Iterable[str]) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        for schema in schemas:
            conn.executescript(schema)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


def like(text: str) -> str:
    """A LIKE pattern matching ``text`` anywhere, with wildcards escaped (use ESCAPE '\\')."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
