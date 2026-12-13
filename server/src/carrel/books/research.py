"""Finding sources for a new book and reading their tables of contents.

One conversation with Claude, using the server-side web search and web fetch
tools and three client tools it calls in turn, so the reader sees each step
finish: note_understanding, record_sources (only when searching the web) and
record_contents. The tools only record what Claude found; :class:`Hooks` says
what to do with it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from ..core import claude
from .schemas import TOPICS_PER_DEPTH, BookInputs
from .store import SourceRow

log = logging.getLogger(__name__)

MAX_REQUESTS = 14  # tool rounds plus pause_turn resumes


@dataclass(frozen=True)
class Found:
    kind: str  # "book" or "write-up"
    title: str
    author: str
    url: str


class Hooks(Protocol):
    def understood(self, summary: str) -> None: ...
    def searching(self, query: str) -> None: ...
    def found(self, sources: list[Found]) -> list[SourceRow]: ...
    def reading(self, url: str) -> None: ...
    def contents(self, tocs: dict[int, list[str]]) -> None: ...


SYSTEM = """\
You gather sources for a self-study book. The learner has named an area, what \
they want to be able to do, and what they already know. The book's topics will \
be merged from the tables of contents of the sources you gather, so good sources \
make a good book.

Work in steps and call a tool at the end of each. The learner sees only those \
tool calls, so don't write anything else.\
"""

_UNDERSTAND = (
    "Call note_understanding with one sentence restating the area for this learner: "
    'what it covers and who it\'s for. For example: "Systems that run AI agents on '
    'their own, for someone who will build one."'
)
_SEARCH = (
    "Search the web for 5–10 strong sources on the area, chosen for this learner's goal: "
    "reference books, and engineering write-ups by practitioners (articles, papers, "
    "documentation, talks). Prefer specific, well-regarded and recent work; skip listicles, "
    "course ads and SEO pages, and anything that repeats a source you already have. Then "
    "call record_sources with what you found. Leave out the learner's own sources; they're "
    "already recorded."
)
_CONTENTS = (
    "Get each source's table of contents: chapter and section titles for a book, section "
    "headings for a write-up. {how} Then call record_contents with the titles for each "
    "source, using the source numbers you were given. Leave a source out rather than guess "
    "titles you aren't sure of."
)
_HOW_FETCH = (
    "Fetch a page when it helps (a publisher's or author's page that lists the contents, "
    "or the write-up itself); for a well-known book you may know its contents already."
)
_HOW_RECALL = "Use the contents you know reliably."

_SUMMARY_TOOL = {
    "name": "note_understanding",
    "description": "Record, in one sentence, what the area covers and who the book is for.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {"summary": {"type": "string"}},
        "required": ["summary"],
        "additionalProperties": False,
    },
}
_SOURCES_TOOL = {
    "name": "record_sources",
    "description": "Record the sources you found. Returns every source with the number to use for it.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "sources": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": ["book", "write-up"]},
                        "title": {"type": "string"},
                        "author": {"type": "string", "description": "Authors or publisher; empty if unknown."},
                        "url": {"type": "string", "description": "Where it can be read or bought; empty if none."},
                    },
                    "required": ["kind", "title", "author", "url"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["sources"],
        "additionalProperties": False,
    },
}
_CONTENTS_TOOL = {
    "name": "record_contents",
    "description": "Record the table of contents of each source you could read.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "contents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "source": {"type": "integer", "description": "The source's number."},
                        "titles": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["source", "titles"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["contents"],
        "additionalProperties": False,
    },
}
_WEB_SEARCH = {"type": "web_search_20260318", "name": "web_search", "max_uses": 8}
_WEB_FETCH = {
    "type": "web_fetch_20260318",
    "name": "web_fetch",
    "max_uses": 10,
    "max_content_tokens": 20000,
    "response_inclusion": "excluded",
}


def needed(inputs: BookInputs) -> bool:
    """Whether there is anything to research: the web, or sources to read."""
    return inputs.search_web or any(s.kind != "notes" for s in inputs.sources)


def _numbered(sources: list[SourceRow]) -> str:
    lines = []
    for i, s in enumerate(sources, start=1):
        detail = ", ".join(x for x in (s.kind, s.author, s.url) if x)
        lines.append(f"{i}. {s.title} ({detail})")
    return "\n".join(lines)


def _request(inputs: BookInputs, own: list[SourceRow]) -> str:
    lines = [f"Area: {inputs.area}"]
    if inputs.goal:
        lines.append(f"What I want to be able to do: {inputs.goal}")
    if inputs.known:
        lines.append(f"What I already know: {inputs.known}")
    lines.append(f"Depth: {inputs.depth}, about {TOPICS_PER_DEPTH[inputs.depth]} topics.")
    readable = [s for s in own if s.kind != "notes"]
    lines.append("")
    lines.append("My sources:" if readable else "My sources: none.")
    if readable:
        lines.append(_numbered(readable))

    fetch = inputs.search_web or any(s.url for s in readable)
    steps = [_UNDERSTAND]
    if inputs.search_web:
        steps.append(_SEARCH)
    steps.append(_CONTENTS.format(how=_HOW_FETCH if fetch else _HOW_RECALL))
    lines.append("")
    lines.append("Steps:")
    lines.extend(f"{i}. {step}" for i, step in enumerate(steps, start=1))
    return "\n".join(lines)


async def research(inputs: BookInputs, own: list[SourceRow], hooks: Hooks) -> None:
    """Run the research conversation, reporting each step through ``hooks``."""
    readable = [s for s in own if s.kind != "notes"]
    fetch = inputs.search_web or any(s.url for s in readable)
    tools: list[dict[str, Any]] = [_SUMMARY_TOOL]
    if inputs.search_web:
        tools += [_WEB_SEARCH, _SOURCES_TOOL]
    if fetch:
        tools.append(_WEB_FETCH)
    tools.append(_CONTENTS_TOOL)

    numbered = readable  # the sources record_contents refers to, by number
    messages: list[dict[str, Any]] = [{"role": "user", "content": _request(inputs, own)}]
    container: str | None = None
    nudged = False

    def on_block(block: Any) -> None:
        if block.type != "server_tool_use":
            return
        args = block.input if isinstance(block.input, dict) else {}
        if block.name == "web_search" and args.get("query"):
            hooks.searching(str(args["query"]))
        elif block.name == "web_fetch" and args.get("url"):
            hooks.reading(str(args["url"]))

    for _ in range(MAX_REQUESTS):
        final = await claude.message(
            system=SYSTEM,
            messages=messages,
            tools=tools,
            effort="medium",
            max_tokens=16000,
            container=container,
            cache=True,
            on_block=on_block,
        )
        if getattr(final, "container", None):
            container = final.container.id
        content = claude.echo(final.content)
        messages.append({"role": "assistant", "content": content})
        if final.stop_reason == "pause_turn":
            continue  # the server's tool loop paused; sending the turn back resumes it

        calls = [b for b in content if b["type"] == "tool_use"]
        if not calls:
            if nudged:
                log.warning("research ended without recording contents")
                return
            nudged = True
            messages.append({"role": "user", "content": "Continue with the next step: call its tool."})
            continue

        results = []
        for call in calls:
            args = call.get("input") or {}
            if call["name"] == "note_understanding":
                hooks.understood(str(args.get("summary", "")).strip())
                reply = "Noted. Go on to the next step."
            elif call["name"] == "record_sources":
                found = [
                    Found(
                        kind="write-up" if s.get("kind") == "write-up" else "book",
                        title=str(s.get("title", "")).strip(),
                        author=str(s.get("author", "")).strip(),
                        url=str(s.get("url", "")).strip(),
                    )
                    for s in args.get("sources", [])
                    if str(s.get("title", "")).strip()
                ]
                numbered = [s for s in hooks.found(found) if s.kind != "notes"]
                reply = "Recorded. Number the sources like this:\n" + _numbered(numbered)
            elif call["name"] == "record_contents":
                tocs: dict[int, list[str]] = {}
                for entry in args.get("contents", []):
                    index = entry.get("source")
                    titles = [str(t).strip() for t in entry.get("titles", []) if str(t).strip()]
                    if isinstance(index, int) and 1 <= index <= len(numbered) and titles:
                        tocs[numbered[index - 1].id] = titles
                hooks.contents(tocs)
                return  # the last step
            else:
                reply = f"Unknown tool {call['name']}."
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": reply})
        messages.append({"role": "user", "content": results})

    log.warning("research stopped after %d requests", MAX_REQUESTS)
