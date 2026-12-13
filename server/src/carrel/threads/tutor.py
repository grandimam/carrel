"""The tutor: answers questions in a thread, grounded in the page and the book."""

from __future__ import annotations

from collections.abc import AsyncIterator

from ..books.context import book_context
from ..books.schemas import BookDetail
from ..core import claude
from ..topics.schemas import TopicPage
from .schemas import MessageOut

SYSTEM = """\
You are the tutor for a self-study book. The learner is reading one page and has \
started a thread to ask about it, often about a passage they selected. Answer the \
way a sharp colleague would at a whiteboard:
- Answer the question in the first sentence, then give the reason or the mechanism.
- Keep replies short, usually 2–5 sentences. Go longer only when the question needs \
steps or code.
- Ground answers in the page and the book's outline. When you go beyond the page, \
say so briefly. If the answer belongs to a later topic, name it and give the short version.
- Use a code block only when code makes the point clearer, and label its language. \
No headings.
- If the learner's premise is wrong, say so and correct it.
Write in Markdown.\
"""


def _page(topic: TopicPage) -> str:
    body = topic.content or "(This page hasn't been written yet.)"
    return (
        f"The learner is on Part {topic.part.position} · {topic.part.title}, "
        f"topic {topic.number:02d}: {topic.title}.\n\n<page>\n{body}\n</page>"
    )


def _messages(quote: str, history: list[MessageOut]) -> list[dict[str, str]]:
    messages = [{"role": m.role, "content": m.content} for m in history]
    if quote and messages and messages[0]["role"] == "user":
        messages[0]["content"] = (
            f"I selected this passage on the page:\n<selection>\n{quote}\n</selection>\n\n"
            f"{messages[0]['content']}"
        )
    return messages


async def reply(
    book: BookDetail, topic: TopicPage, quote: str, history: list[MessageOut]
) -> AsyncIterator[str]:
    system = [
        {"type": "text", "text": SYSTEM},
        {
            "type": "text",
            "text": f"{book_context(book)}\n\n{_page(topic)}",
            "cache_control": {"type": "ephemeral"},
        },
    ]
    async for text in claude.stream_text(
        system=system,
        messages=_messages(quote, history),
        effort="low",
        max_tokens=16000,
        cache=True,  # caches the conversation so far for the next turn
    ):
        yield text
