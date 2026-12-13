"""Threads: a conversation with the tutor about one topic, often started from a passage."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ThreadIn(BaseModel):
    quote: str = Field(default="", max_length=4000)
    content: str = Field(min_length=1, max_length=20000)


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


class MessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class ThreadSummary(BaseModel):
    id: int
    title: str
    quote: str
    topic_id: int
    topic_number: int
    topic_title: str
    book_id: int
    book_title: str
    message_count: int
    updated_at: str


class ThreadDetail(ThreadSummary):
    messages: list[MessageOut]
    pending: bool  # the tutor is writing a reply right now
