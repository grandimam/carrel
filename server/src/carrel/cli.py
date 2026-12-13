"""Command line: ``carrel serve`` runs the API, ``carrel seed`` adds the sample book,
``carrel import`` adds a folder of Markdown files as a book."""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from .core.config import settings


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="carrel")
    parser.add_argument("--data-dir", type=Path, help="where carrel.db lives (env CARREL_DATA_DIR)")
    commands = parser.add_subparsers(dest="command")

    serve = commands.add_parser("serve", help="run the API server (default)")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--reload", action="store_true", help="restart on code changes")

    commands.add_parser("seed", help="add the sample book 'Agent platforms'")

    add = commands.add_parser("import", help="add a folder of Markdown files as a book")
    add.add_argument("folder", type=Path, help="subfolders become parts, files become pages")

    args = parser.parse_args(argv)
    if args.data_dir:
        settings.data_dir = args.data_dir.expanduser().resolve()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.command == "seed":
        from .seed import seed

        book_id = seed()
        print(f"Seeded 'Agent platforms' as book {book_id} in {settings.db_path}")
        return

    if args.command == "import":
        from .importer import import_folder

        try:
            book = import_folder(args.folder)
        except (OSError, ValueError) as e:
            parser.exit(1, f"carrel import: {e}\n")
        unwritten = book.topics - book.written
        print(
            f"Added '{book.title}' as book {book.book_id} in {settings.db_path}: "
            f"{book.parts} parts, {book.topics} topics"
            + (f", {unwritten} left for Claude to write" if unwritten else "")
        )
        return

    import uvicorn

    # Propagate to the reloader's child process.
    os.environ["CARREL_DATA_DIR"] = str(settings.data_dir)
    uvicorn.run(
        "carrel.app:create_app",
        factory=True,
        host=getattr(args, "host", "127.0.0.1"),
        port=getattr(args, "port", 8765),
        reload=getattr(args, "reload", False),
        log_level="info",
    )
