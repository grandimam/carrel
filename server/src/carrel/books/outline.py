"""Drafting a book's outline with Claude: merge sources, check, revise.

Each step returns structured output. Merging streams, and its partial JSON is
parsed as it arrives so the reader sees parts appear while they're drafted.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jiter
import pydantic

from ..core import claude
from .schemas import TOPICS_PER_DEPTH, BookInputs, Outline, OutlinePart, OutlineTopic
from .store import SourceRow

_FRAME = """\
You design self-study books. A book is a fixed list of topics grouped into parts. \
Each topic later becomes one short page (a 3–5 minute read). The learner reads the \
pages in order and discusses them with a tutor in threads beside each page.\
"""

_FORM = """\
- title: the subject in 1–4 words, sentence case, no subtitle (for example "Agent platforms").
- description: one sentence on what the book covers, from where it starts to where it ends.
- parts: 3–6 parts, each a layer or stage of the subject, titled in 1–3 words.
- topics: each titled as a short noun phrase a reader would scan for, 2–6 words, \
sentence case, with a brief: one sentence on what that page explains.\
"""

MERGE_SYSTEM = f"""\
{_FRAME}

You're given what the learner wants and the tables of contents of sources on the \
area. Merge them into one book. Write the plan (the part titles, in order) first, \
then the book:
{_FORM}

Organise by the subject, not by source: when several sources cover the same idea, \
it becomes one topic. Order the topics so each builds on the ones before it; the \
first gives the frame for the rest. Aim the whole list at the learner's goal and \
leave out history or trivia that doesn't serve it. Give what the learner already \
knows a quick frame at most. Topics don't overlap. When there are no sources, draw \
on how the area is usually taught.\
"""

CHECK_SYSTEM = f"""\
{_FRAME}

You review a proposed book before the learner sees it, and fix what needs fixing:
- Order: each topic comes after the topics it depends on; the first gives the frame for the rest.
- Gaps: anything the learner needs for their goal that no topic covers.
- Overlap: topics that would repeat each other become one.
- Fit: drop what doesn't serve the goal, keep what the learner already knows to a \
quick frame at most, and keep the total near the target.
- Form:
{_FORM}

Keep what works and change only what makes the book better. In changes, say in one \
short sentence what you changed (for example "Moved observability into Part 4 and \
added a topic on evaluation."), or "No changes needed." Then give the whole book.\
"""

REVISE_SYSTEM = f"""\
{_FRAME}

You revise a proposed book at the learner's request. Make the change they ask for \
and keep the rest as it is, unless the request implies more (making it shorter \
means merging or dropping topics throughout). Keep the form:
{_FORM}

In changes, say in one short sentence what you changed. Then give the whole book.\
"""

_TOPIC = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "brief": {"type": "string"}},
    "required": ["title", "brief"],
    "additionalProperties": False,
}
_PART = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "topics": {"type": "array", "items": _TOPIC}},
    "required": ["title", "topics"],
    "additionalProperties": False,
}
_BOOK = {
    "title": {"type": "string"},
    "description": {"type": "string"},
    "parts": {"type": "array", "items": _PART},
}
MERGE_SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {"type": "array", "items": {"type": "string"}},
        **_BOOK,
    },
    "required": ["plan", "title", "description", "parts"],
    "additionalProperties": False,
}
CHANGE_SCHEMA = {
    "type": "object",
    "properties": {"changes": {"type": "string"}, **_BOOK},
    "required": ["changes", "title", "description", "parts"],
    "additionalProperties": False,
}

# Long tables of contents and notes are cut to keep the request a sensible size.
MAX_TOC_LINES = 150
MAX_NOTES_CHARS = 30_000


@dataclass(frozen=True)
class Partial:
    """What has been drafted so far: complete parts and topics only."""

    title: str
    description: str
    planned: int
    parts: list[OutlinePart]


@dataclass(frozen=True)
class Changed:
    outline: Outline
    changes: str


def _learner(inputs: BookInputs, understanding: str) -> list[str]:
    lines = [f"Area: {inputs.area}"]
    if understanding:
        lines.append(f"In short: {understanding}")
    if inputs.goal:
        lines.append(f"What the learner wants to be able to do: {inputs.goal}")
    if inputs.known:
        lines.append(f"What the learner already knows: {inputs.known}")
    lines.append(f"Depth: {inputs.depth}. Target: about {TOPICS_PER_DEPTH[inputs.depth]} topics in total.")
    return lines


def _sources(sources: list[SourceRow]) -> list[str]:
    if not sources:
        return ["Sources: none."]
    lines = ["Sources:"]
    for i, s in enumerate(sources, start=1):
        by = f" by {s.author}" if s.author else ""
        lines.append(f"\n{i}. {s.title}{by} ({s.kind})")
        if s.kind == "notes" and s.text:
            lines.append("<notes>\n" + s.text[:MAX_NOTES_CHARS] + "\n</notes>")
        elif s.toc:
            lines.extend(f"   - {title}" for title in s.toc[:MAX_TOC_LINES])
        else:
            lines.append("   (contents not available)")
    return lines


def _outline_text(outline: Outline) -> str:
    lines = [f"Title: {outline.title}", f"Description: {outline.description}"]
    number = 0
    for i, part in enumerate(outline.parts, start=1):
        lines.append(f"\nPart {i} · {part.title}")
        for topic in part.topics:
            number += 1
            lines.append(f"  {number:02d} {topic.title} — {topic.brief}")
    return "\n".join(lines)


def _validated(data: dict[str, Any]) -> Outline:
    try:
        outline = Outline.model_validate(
            {
                "title": data.get("title", ""),
                "description": data.get("description", ""),
                "parts": [p for p in data.get("parts", []) if p.get("topics")],
            }
        )
    except pydantic.ValidationError as exc:
        raise claude.ClaudeError("The outline came back incomplete. Try again.") from exc
    return outline


def _parse(text: str) -> dict[str, Any]:
    try:
        data = jiter.from_json(text.encode())
    except ValueError as exc:
        raise claude.ClaudeError("The outline came back malformed. Try again.") from exc
    return data if isinstance(data, dict) else {}


def partial(text: str) -> Partial | None:
    """Parse a merge in progress. The last topic of the last part may still be
    streaming, so it is held back until the next one starts."""
    try:
        data = jiter.from_json(text.encode(), partial_mode="trailing-strings")
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    raw_parts = [p for p in data.get("parts") or [] if isinstance(p, dict) and "topics" in p]
    parts: list[OutlinePart] = []
    for i, raw in enumerate(raw_parts):
        topics = [t for t in raw.get("topics") or [] if isinstance(t, dict) and "brief" in t]
        if i == len(raw_parts) - 1:
            topics = topics[:-1]
        parts.append(
            OutlinePart.model_construct(
                title=str(raw.get("title", "")),
                topics=[OutlineTopic.model_construct(title=str(t["title"]), brief=str(t["brief"])) for t in topics],
            )
        )
    has_title = "description" in data  # the title is complete once the next field starts
    return Partial(
        title=str(data.get("title", "")) if has_title else "",
        description=str(data.get("description", "")) if "parts" in data else "",
        planned=len(data.get("plan") or []),
        parts=parts,
    )


async def merge(
    inputs: BookInputs,
    understanding: str,
    sources: list[SourceRow],
    on_partial: Callable[[str], None] | None = None,
) -> Outline:
    request = "\n".join([*_learner(inputs, understanding), "", *_sources(sources)])
    text = await claude.complete_json(
        system=MERGE_SYSTEM,
        messages=[{"role": "user", "content": request}],
        schema=MERGE_SCHEMA,
        effort="medium",
        max_tokens=32000,
        on_text=on_partial,
    )
    return _validated(_parse(text))


async def _change(system: str, request: str) -> Changed:
    text = await claude.complete_json(
        system=system,
        messages=[{"role": "user", "content": request}],
        schema=CHANGE_SCHEMA,
        effort="medium",
        max_tokens=32000,
    )
    data = _parse(text)
    return Changed(outline=_validated(data), changes=str(data.get("changes", "")).strip())


async def check(inputs: BookInputs, understanding: str, outline: Outline) -> Changed:
    request = "\n".join([*_learner(inputs, understanding), "", "Proposed book:", _outline_text(outline)])
    return await _change(CHECK_SYSTEM, request)


async def revise(inputs: BookInputs, understanding: str, outline: Outline, instruction: str) -> Changed:
    request = "\n".join(
        [
            *_learner(inputs, understanding),
            "",
            "Current book:",
            _outline_text(outline),
            "",
            f"The learner asks: {instruction}",
        ]
    )
    return await _change(REVISE_SYSTEM, request)
