"""Finding sources for a new book and reading their tables of contents.

Three steps, so the reader sees each one finish: restate the area, find
sources on the web (only when asked to), and read each source's table of
contents. :class:`Hooks` says what to do with what Claude found.

Through the Claude API this is one conversation, using the server-side web
search and web fetch tools and three client tools Claude calls in turn:
note_understanding, record_sources and record_contents. The tools only record
what Claude found. Through Claude Code each step is a run of its own, with
Claude Code's WebSearch or WebFetch, answering with the same fields as
structured output.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from ..core import claude, claude_code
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


_ROLE = """\
You gather sources for a self-study book. The learner has named an area, what \
they want to be able to do, and what they already know. The book's topics will \
be merged from the tables of contents of the sources you gather, so good sources \
make a good book.\
"""
SYSTEM = _ROLE + (
    "\n\nWork in steps and call a tool at the end of each. The learner sees only those "
    "tool calls, so don't write anything else."
)
STEP_SYSTEM = _ROLE + "\n\nDo the one step you're given, then answer with what it asks for."

_RESTATE = (
    "one sentence restating the area for this learner: what it covers and who it's for. "
    'For example: "Systems that run AI agents on their own, for someone who will build one."'
)
_FIND = (
    "Search the web for 5–10 strong sources on the area, chosen for this learner's goal: "
    "reference books, and engineering write-ups by practitioners (articles, papers, "
    "documentation, talks). Prefer specific, well-regarded and recent work; skip listicles, "
    "course ads and SEO pages, and anything that repeats a source you already have."
)
_READ = (
    "Get each source's table of contents: chapter and section titles for a book, section "
    "headings for a write-up. {how}"
)
_LEAVE_OUT = "Leave a source out rather than guess titles you aren't sure of."

# Steps of the API conversation, each ending in a tool call.
_UNDERSTAND = "Call note_understanding with " + _RESTATE
_SEARCH = _FIND + " Then call record_sources with what you found. Leave out the learner's own sources; they're already recorded."
_CONTENTS = _READ + " Then call record_contents with the titles for each source, using the source numbers you were given. " + _LEAVE_OUT

# Steps run one at a time through Claude Code, each answered as structured output.
_UNDERSTAND_ALONE = "Answer with " + _RESTATE
_SEARCH_ALONE = _FIND + " Search at most 8 times. Answer with what you found, leaving out the learner's own sources."
_CONTENTS_ALONE = _READ + " Fetch at most 10 pages. Answer with the titles for each source, using its number above. " + _LEAVE_OUT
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


def _learner(inputs: BookInputs, heading: str, sources: list[SourceRow]) -> list[str]:
    lines = [f"Area: {inputs.area}"]
    if inputs.goal:
        lines.append(f"What I want to be able to do: {inputs.goal}")
    if inputs.known:
        lines.append(f"What I already know: {inputs.known}")
    lines.append(f"Depth: {inputs.depth}, about {TOPICS_PER_DEPTH[inputs.depth]} topics.")
    lines.append("")
    lines.append(f"{heading}:" if sources else f"{heading}: none.")
    if sources:
        lines.append(_numbered(sources))
    return lines


def _found(args: dict[str, Any]) -> list[Found]:
    return [
        Found(
            kind="write-up" if s.get("kind") == "write-up" else "book",
            title=str(s.get("title", "")).strip(),
            author=str(s.get("author", "")).strip(),
            url=str(s.get("url", "")).strip(),
        )
        for s in args.get("sources", [])
        if str(s.get("title", "")).strip()
    ]


def _tocs(args: dict[str, Any], numbered: list[SourceRow]) -> dict[int, list[str]]:
    tocs: dict[int, list[str]] = {}
    for entry in args.get("contents", []):
        index = entry.get("source")
        titles = [str(t).strip() for t in entry.get("titles", []) if str(t).strip()]
        if isinstance(index, int) and 1 <= index <= len(numbered) and titles:
            tocs[numbered[index - 1].id] = titles
    return tocs


async def research(inputs: BookInputs, own: list[SourceRow], hooks: Hooks) -> None:
    """Run the research, reporting each step through ``hooks``."""
    if claude.uses_api():
        await _converse(inputs, own, hooks)
    else:
        await _in_steps(inputs, own, hooks)


async def _in_steps(inputs: BookInputs, own: list[SourceRow], hooks: Hooks) -> None:
    """Through Claude Code: one run per step, each answered as structured output."""
    readable = [s for s in own if s.kind != "notes"]
    fetch = inputs.search_web or any(s.url for s in readable)

    def on_tool(name: str, args: dict[str, Any]) -> None:
        if name == "WebSearch" and args.get("query"):
            hooks.searching(str(args["query"]))
        elif name == "WebFetch" and args.get("url"):
            hooks.reading(str(args["url"]))

    async def step(lines: list[str], task: str, tool: dict[str, Any], **options: Any) -> dict[str, Any]:
        text = await claude_code.complete_json(
            system=STEP_SYSTEM,
            messages=[{"role": "user", "content": "\n".join([*lines, "", task])}],
            schema=tool["input_schema"],
            max_tokens=16000,
            on_tool=on_tool,
            **options,
        )
        data = json.loads(text)
        return data if isinstance(data, dict) else {}

    mine = _learner(inputs, "My sources", readable)
    summary = str((await step(mine, _UNDERSTAND_ALONE, _SUMMARY_TOOL, effort="low")).get("summary", "")).strip()
    hooks.understood(summary)
    restated = ["", f"The area, restated: {summary}"]

    numbered = readable  # the sources the contents refer to, by number
    if inputs.search_web:
        found = await step([*mine, *restated], _SEARCH_ALONE, _SOURCES_TOOL, effort="medium", tools=["WebSearch"])
        numbered = [s for s in hooks.found(_found(found)) if s.kind != "notes"]
    if not numbered:
        hooks.contents({})
        return
    read = _CONTENTS_ALONE.format(how=_HOW_FETCH if fetch else _HOW_RECALL)
    every = _learner(inputs, "Sources", numbered)
    contents = await step(
        [*every, *restated], read, _CONTENTS_TOOL, effort="medium", tools=["WebFetch"] if fetch else []
    )
    hooks.contents(_tocs(contents, numbered))


def _request(inputs: BookInputs, own: list[SourceRow]) -> str:
    readable = [s for s in own if s.kind != "notes"]
    lines = _learner(inputs, "My sources", readable)
    fetch = inputs.search_web or any(s.url for s in readable)
    steps = [_UNDERSTAND]
    if inputs.search_web:
        steps.append(_SEARCH)
    steps.append(_CONTENTS.format(how=_HOW_FETCH if fetch else _HOW_RECALL))
    lines.append("")
    lines.append("Steps:")
    lines.extend(f"{i}. {step}" for i, step in enumerate(steps, start=1))
    return "\n".join(lines)


async def _converse(inputs: BookInputs, own: list[SourceRow], hooks: Hooks) -> None:
    """Through the Claude API: one conversation, a tool call ending each step."""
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
                numbered = [s for s in hooks.found(_found(args)) if s.kind != "notes"]
                reply = "Recorded. Number the sources like this:\n" + _numbered(numbered)
            elif call["name"] == "record_contents":
                hooks.contents(_tocs(args, numbered))
                return  # the last step
            else:
                reply = f"Unknown tool {call['name']}."
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": reply})
        messages.append({"role": "user", "content": results})

    log.warning("research stopped after %d requests", MAX_REQUESTS)
