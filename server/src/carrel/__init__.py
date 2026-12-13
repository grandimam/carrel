"""Carrel's server: a local API for books you learn from, their pages, and tutor threads."""

from __future__ import annotations

__version__ = "0.1.0"


def main() -> None:
    from .cli import main as cli_main

    cli_main()
