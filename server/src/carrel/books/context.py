"""How a book is described to Claude. Shared by the page writer and the tutor.

The text is stable for a given book, so callers put it in a cached system block.
"""

from __future__ import annotations

from .schemas import BookDetail


def book_context(book: BookDetail) -> str:
    lines = [f"Book: {book.title}"]
    if book.description:
        lines.append(f"About: {book.description}")
    lines.append(f"Area: {book.area}")
    if book.goal:
        lines.append(f"The learner wants to be able to: {book.goal}")
    if book.known:
        lines.append(f"The learner already knows: {book.known}")
    lines.append(f"Depth: {book.depth}")
    if book.sources:
        lines.append("Built from:")
        lines.extend(f"- {s.title} ({s.kind})" for s in book.sources)
    lines.append("")
    lines.append("Outline:")
    for part in book.parts:
        lines.append(f"Part {part.position} · {part.title}")
        for topic in part.topics:
            brief = f" — {topic.brief}" if topic.brief else ""
            lines.append(f"  {topic.number:02d} {topic.title}{brief}")
    return "\n".join(lines)
