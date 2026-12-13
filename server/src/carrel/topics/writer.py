"""Writing a topic's page with Claude."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ..books.context import book_context
from ..books.schemas import BookDetail
from ..core import claude
from .schemas import TopicPage

WORDS_PER_DEPTH = {"overview": 450, "standard": 700, "deep": 1000}

SYSTEM = """\
You write the pages of a self-study book. Each page explains one topic to a learner \
who reads the book in order and can ask a tutor follow-up questions beside the page.

Write the page for the topic you're given:
- Open with the idea itself, in plain words. No preamble, no restating the title.
- Short paragraphs of 2–4 sentences, concrete and specific. A worked example or a \
specific scenario beats abstraction.
- Use `##` subheadings only when the page has distinct parts, two or three at most. \
No `#` heading: the title is shown above the page.
- Use a table, a code block or a short list only where it shows something prose \
can't, such as steps with their states, a comparison, or a few lines of code. One \
or two per page at most. Label code blocks with their language.
- Build on the topics before this one in the outline. Don't explain later topics; \
point ahead in a sentence at most.
- No closing summary or takeaways. End on the point that matters most for what comes next.
Return only the page, in Markdown.\
"""


def _request(book: BookDetail, topic: TopicPage) -> str:
    lines = [f"Write the page for topic {topic.number:02d}: {topic.title}."]
    if topic.brief:
        lines.append(f"What it explains: {topic.brief}")
    lines.append(f"Length: about {WORDS_PER_DEPTH[book.depth]} words.")
    return "\n".join(lines)


async def write(book: BookDetail, topic: TopicPage) -> AsyncIterator[str]:
    system = [
        {"type": "text", "text": SYSTEM},
        # Stable per book, so every page of the book reuses the cached prefix.
        {"type": "text", "text": book_context(book), "cache_control": {"type": "ephemeral"}},
    ]
    async for text in claude.stream_text(
        system=system,
        messages=[{"role": "user", "content": _request(book, topic)}],
        effort="medium",
        max_tokens=32000,
    ):
        yield text
