"""Books: what to learn, the sources it's built from, and its fixed outline of parts and topics.

A new book is a draft until the reader adds it to the library. Building a draft
runs in the background in five stages (see ``builder.py``); its progress is
saved on the draft so the reader can leave and come back.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Depth = Literal["overview", "standard", "deep"]
SourceKind = Literal["book", "write-up", "link", "notes"]
SourceOrigin = Literal["user", "found"]
Status = Literal["draft", "active"]

# Roughly how many topics each depth asks for.
TOPICS_PER_DEPTH: dict[str, int] = {"overview": 10, "standard": 20, "deep": 32}


# ---- inputs -----------------------------------------------------------------


class SourceIn(BaseModel):
    """A source the reader adds: a book by title, a link, or a text file's contents."""

    kind: SourceKind = "book"
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(default="", max_length=2000)
    text: str = Field(default="", max_length=200_000)


class BookInputs(BaseModel):
    area: str = Field(min_length=2, max_length=300)
    goal: str = Field(default="", max_length=300)
    known: str = Field(default="", max_length=500)
    depth: Depth = "standard"
    search_web: bool = True
    sources: list[SourceIn] = Field(default_factory=list, max_length=40)


class OutlineTopic(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    brief: str = Field(default="", max_length=600)


class OutlinePart(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    topics: list[OutlineTopic] = Field(min_length=1)


class Outline(BaseModel):
    """A proposed or edited outline."""

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=600)
    parts: list[OutlinePart] = Field(min_length=1)


class BuildIn(BaseModel):
    """Start building a draft. With inputs, start over from them; without,
    keep the sources found so far and draft the outline again."""

    inputs: BookInputs | None = None


class ReviseIn(BaseModel):
    instruction: str = Field(min_length=2, max_length=1000)


# ---- build progress ---------------------------------------------------------

StageKey = Literal["understand", "sources", "contents", "merge", "check"]
StageState = Literal["wait", "run", "done", "skip"]
BuildState = Literal["building", "ready", "failed", "stopped"]


class Stage(BaseModel):
    key: StageKey
    state: StageState = "wait"
    label: str
    detail: str = ""


class Build(BaseModel):
    state: BuildState = "building"
    stages: list[Stage]
    part: int = 0  # the part being drafted while merging
    parts: int = 0  # how many parts are planned
    understanding: str = ""  # one sentence restating the area for this reader
    changes: str = ""  # what the last check or revision changed
    error: str | None = None

    def stage(self, key: StageKey) -> Stage:
        return next(s for s in self.stages if s.key == key)


# ---- outputs ----------------------------------------------------------------


class SourceOut(BaseModel):
    id: int
    origin: SourceOrigin
    kind: SourceKind
    title: str
    author: str
    url: str
    contents_count: int  # titles read from its table of contents


class TopicRef(BaseModel):
    id: int
    number: int
    title: str


class PartRef(BaseModel):
    id: int
    position: int
    title: str


class TopicOut(TopicRef):
    part_id: int
    brief: str
    written: bool
    read: bool
    thread_count: int


class PartOut(PartRef):
    topics: list[TopicOut]


class BookSummary(BaseModel):
    id: int
    number: int  # drafts report the number they will get when added
    status: Status
    title: str
    description: str
    area: str
    topic_count: int
    read_count: int
    thread_count: int
    last_topic_id: int | None
    opened_at: str | None
    created_at: str
    build_state: BuildState | None


class BookDetail(BookSummary):
    goal: str
    known: str
    depth: Depth
    search_web: bool
    sources: list[SourceOut]
    parts: list[PartOut]
    build: Build | None


class Revised(BaseModel):
    book: BookDetail
    changes: str
