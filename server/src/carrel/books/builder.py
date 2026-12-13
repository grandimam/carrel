"""Building a draft: understand the area, find sources, read their contents,
merge them into parts and topics, then check order and gaps.

The build runs as a background job and saves its progress on the draft after
every step, so the reader can leave the page; the client polls the draft.
Stopping cancels the job and clears the half-made outline.
"""

from __future__ import annotations

import asyncio
import time
from urllib.parse import urlparse

from ..core.claude import ClaudeError
from ..core.jobs import jobs
from . import outline, research, store
from .research import Found
from .schemas import Build, BookInputs, Outline, Stage, StageKey
from .store import SourceRow

FAILED = "Something went wrong while building. Try again."
PARTIAL_EVERY = 0.4  # seconds between saves of the outline while it streams

_WAITING: dict[StageKey, str] = {
    "understand": "Understanding the area",
    "sources": "Finding sources",
    "contents": "Reading their tables of contents",
    "merge": "Merging into parts and topics",
    "check": "Checking order and gaps",
}


def key(book_id: int) -> str:
    return f"book:{book_id}"


def is_building(book_id: int) -> bool:
    return jobs.is_running(key(book_id))


def fresh_build(inputs: BookInputs) -> Build:
    build = Build(stages=[Stage(key=k, label=label) for k, label in _WAITING.items()])
    if not inputs.search_web:
        build.stage("sources").label = "Gathering your sources"
    return build


def redo_outline(build: Build) -> Build:
    """Keep the research, draft the outline again."""
    again = build.model_copy(deep=True)
    again.state, again.error, again.part, again.parts, again.changes = "building", None, 0, 0, ""
    for stage in again.stages:
        if stage.key in ("merge", "check"):
            stage.state, stage.label, stage.detail = "wait", _WAITING[stage.key], ""
    return again


def research_done(build: Build) -> bool:
    return all(s.state in ("done", "skip") for s in build.stages if s.key in ("understand", "sources", "contents"))


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def _describe(sources: list[SourceRow]) -> str:
    books = sum(s.kind == "book" for s in sources)
    writeups = sum(s.kind in ("write-up", "link") for s in sources)
    notes = sum(s.kind == "notes" for s in sources)
    parts = []
    if books:
        parts.append(_plural(books, "reference book"))
    if writeups:
        parts.append(_plural(writeups, "write-up"))
    if notes:
        parts.append(_plural(notes, "set of notes", "sets of notes"))
    if not parts:
        return ""
    text = " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)
    return text[0].upper() + text[1:] + "."


class Tracker:
    """Saves build progress as the research and drafting report it."""

    def __init__(self, book_id: int, inputs: BookInputs, build: Build) -> None:
        self.book_id = book_id
        self.inputs = inputs
        self.build = build
        self._saved_at = 0.0

    def save(self) -> None:
        store.set_build(self.book_id, self.build)

    def set(self, stage_key: StageKey, state: str, label: str | None = None, detail: str | None = None) -> None:
        stage = self.build.stage(stage_key)
        stage.state = state  # type: ignore[assignment]
        if label is not None:
            stage.label = label
        if detail is not None:
            stage.detail = detail
        self.save()

    # research.Hooks

    def understood(self, summary: str) -> None:
        self.build.understanding = summary
        self.set("understand", "done", "Understood the area", summary)
        self.set("sources", "run", detail="Searching the web" if self.inputs.search_web else "")
        if not self.inputs.search_web:
            self._own_sources()

    def searching(self, query: str) -> None:
        self.set("sources", "run", detail=f"Searching “{query}”")

    def found(self, sources: list[Found]) -> list[SourceRow]:
        store.add_found_sources(self.book_id, [(s.kind, s.title, s.author, s.url) for s in sources])
        every = store.sources(self.book_id)
        self.set("sources", "done", f"Found {_plural(len(every), 'source')}", _describe(every))
        self.set("contents", "run")
        return every

    def reading(self, url: str) -> None:
        host = urlparse(url).netloc.removeprefix("www.") or url
        self.set("contents", "run", detail=f"Reading {host}")

    def contents(self, tocs: dict[int, list[str]]) -> None:
        store.set_tocs(tocs)
        titles = sum(len(t) for t in tocs.values())
        if titles:
            detail = f"{_plural(titles, 'chapter and section title')} collected."
            self.set("contents", "done", "Read their tables of contents", detail)
        else:
            self.set("contents", "skip", "No tables of contents", "Drafting from what's known about the area.")

    # stages that run without Claude

    def _own_sources(self) -> None:
        own = store.sources(self.book_id)
        if own:
            self.set("sources", "done", f"Using your {_plural(len(own), 'source')}", _describe(own))
            self.set("contents", "run")
        else:
            self.set("sources", "skip", "No sources", "Web search is off.")

    def skip_research(self) -> None:
        """Nothing to look up: no web search and only notes (or nothing) to go on."""
        detail = self.inputs.area + (f", to {self.inputs.goal[0].lower()}{self.inputs.goal[1:]}" if self.inputs.goal else "")
        self.set("understand", "done", "Understood the area", detail)
        self._own_sources()
        notes = [s for s in store.sources(self.book_id) if s.kind == "notes"]
        if notes:
            self.set("contents", "done", "Read your notes", _describe(notes))
        else:
            self.set("contents", "skip", "No tables of contents", "Drafting from what's known about the area.")

    def close_research(self) -> None:
        """Research ended; settle any stage it didn't report."""
        for stage in self.build.stages:
            if stage.key in ("understand", "sources", "contents") and stage.state in ("wait", "run"):
                stage.state = "skip"
                if stage.key == "sources":
                    stage.label, stage.detail = "No sources found", "Drafting from what's known about the area."
                elif stage.key == "contents":
                    stage.label, stage.detail = "No tables of contents", "Drafting from what's known about the area."
        self.save()

    # merging

    def partial(self, text: str) -> None:
        now = time.monotonic()
        if now - self._saved_at < PARTIAL_EVERY:
            return
        self._saved_at = now
        draft = outline.partial(text)
        if draft is None:
            return
        store.replace_outline(self.book_id, draft.title, draft.description, draft.parts)
        self.build.parts = max(draft.planned, len(draft.parts))
        self.build.part = max(len(draft.parts), 1) if draft.planned else 0
        stage = self.build.stage("merge")
        stage.detail = f"Part {self.build.part} of {self.build.parts}" if self.build.parts else ""
        self.save()

    def merged(self, result: Outline) -> None:
        store.replace_outline(self.book_id, result.title, result.description, result.parts)
        topics = sum(len(p.topics) for p in result.parts)
        self.build.part = self.build.parts = len(result.parts)
        detail = f"{_plural(len(result.parts), 'part')}, {_plural(topics, 'topic')}."
        self.set("merge", "done", "Merged into parts and topics", detail)
        self.set("check", "run")

    def checked(self, result: outline.Changed) -> None:
        store.replace_outline(self.book_id, result.outline.title, result.outline.description, result.outline.parts)
        self.build.changes = result.changes
        self.build.state = "ready"
        self.set("check", "done", "Checked order and gaps", result.changes or "No changes needed.")

    def stopped(self) -> None:
        store.replace_outline(self.book_id, "", "", [])
        self.build.state = "stopped"
        for stage in self.build.stages:
            if stage.state == "run":
                stage.state = "wait"
        self.save()

    def failed(self, message: str) -> None:
        self.build.state = "failed"
        self.build.error = message
        for stage in self.build.stages:
            if stage.state == "run":
                stage.state = "wait"
        self.save()


async def run(book_id: int, outline_only: bool) -> None:
    inputs = store.inputs(book_id)
    book = store.get(book_id)
    if inputs is None or book is None or book.build is None:
        raise ClaudeError("This draft was deleted.")
    tracker = Tracker(book_id, inputs, book.build)
    try:
        if not outline_only:
            if research.needed(inputs):
                tracker.set("understand", "run")
                own = [s for s in store.sources(book_id) if s.origin == "user"]
                await research.research(inputs, own, tracker)
                tracker.close_research()
            else:
                tracker.skip_research()
        tracker.set("merge", "run")
        merged = await outline.merge(inputs, tracker.build.understanding, store.sources(book_id), tracker.partial)
        tracker.merged(merged)
        tracker.checked(await outline.check(inputs, tracker.build.understanding, merged))
    except asyncio.CancelledError:
        tracker.stopped()
        raise
    except ClaudeError as exc:
        tracker.failed(str(exc))
        raise
    except Exception:
        tracker.failed(FAILED)
        raise


def start(book_id: int, outline_only: bool) -> None:
    async def work(_job: object) -> None:
        await run(book_id, outline_only)

    jobs.start(key(book_id), work)


def stop(book_id: int) -> bool:
    return jobs.cancel(key(book_id))
