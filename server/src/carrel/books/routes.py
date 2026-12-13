"""HTTP routes for books: start a draft, follow and stop its build, revise and
edit it, add it to the library, read it, delete it."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from ..core.claude import ClaudeError
from . import builder, outline, store
from .schemas import BookDetail, BookInputs, BuildIn, Outline, Revised, ReviseIn

router = APIRouter(prefix="/api/books", tags=["books"])


def _book(book_id: int) -> BookDetail:
    book = store.get(book_id)
    if book is None:
        raise HTTPException(404, "Book not found")
    return book


def _draft(book_id: int, *, idle: bool = True) -> BookDetail:
    book = _book(book_id)
    if book.status != "draft":
        raise HTTPException(409, "This book is already in the library; its topics are fixed.")
    if idle and builder.is_building(book_id):
        raise HTTPException(409, "This draft is still being built.")
    return book


@router.post("", response_model=BookDetail, status_code=201)
async def create(inputs: BookInputs) -> BookDetail:
    """Save the reader's answers as a draft and start building it."""
    book_id = store.create_draft(inputs, builder.fresh_build(inputs))
    builder.start(book_id, outline_only=False)
    return _book(book_id)


@router.post("/{book_id}/build", response_model=BookDetail)
async def build(book_id: int, body: BuildIn) -> BookDetail:
    """Build a draft again: from new answers, or (without them) just its outline."""
    book = _draft(book_id)
    if body.inputs is not None:
        store.restart_draft(book_id, body.inputs, builder.fresh_build(body.inputs))
        builder.start(book_id, outline_only=False)
    elif book.build is not None and builder.research_done(book.build):
        store.replace_outline(book_id, book.title, book.description, [])
        store.set_build(book_id, builder.redo_outline(book.build))
        builder.start(book_id, outline_only=True)
    else:
        inputs = store.inputs(book_id)
        assert inputs is not None
        store.restart_draft(book_id, inputs, builder.fresh_build(inputs))
        builder.start(book_id, outline_only=False)
    return _book(book_id)


@router.delete("/{book_id}/build", response_model=BookDetail)
async def stop(book_id: int) -> BookDetail:
    """Stop building. The half-made outline is cleared; the answers stay."""
    _draft(book_id, idle=False)
    if not builder.stop(book_id):
        raise HTTPException(409, "This draft isn't being built.")
    # The job clears up as it unwinds; give it a moment so the reply shows it.
    for _ in range(20):
        if not builder.is_building(book_id):
            break
        await asyncio.sleep(0.05)
    return _book(book_id)


@router.post("/{book_id}/revise", response_model=Revised)
async def revise(book_id: int, body: ReviseIn) -> Revised:
    """Change the proposed outline as the reader asks, in plain words."""
    book = _draft(book_id)
    inputs = store.inputs(book_id)
    if not book.parts or inputs is None:
        raise HTTPException(409, "There's no proposal to revise yet.")
    current = Outline.model_validate(
        {
            "title": book.title,
            "description": book.description,
            "parts": [
                {"title": p.title, "topics": [{"title": t.title, "brief": t.brief} for t in p.topics]}
                for p in book.parts
            ],
        }
    )
    understanding = book.build.understanding if book.build else ""
    try:
        result = await outline.revise(inputs, understanding, current, body.instruction.strip())
    except ClaudeError as exc:
        raise HTTPException(502, str(exc)) from exc
    store.replace_outline(book_id, result.outline.title, result.outline.description, result.outline.parts)
    if book.build is not None:
        book.build.changes = result.changes
        store.set_build(book_id, book.build)
    return Revised(book=_book(book_id), changes=result.changes)


@router.put("/{book_id}/outline", response_model=BookDetail)
async def edit_outline(book_id: int, body: Outline) -> BookDetail:
    _draft(book_id)
    store.replace_outline(book_id, body.title, body.description, body.parts)
    return _book(book_id)


@router.post("/{book_id}/publish", response_model=BookDetail)
async def publish(book_id: int) -> BookDetail:
    book = _draft(book_id)
    if (book.build is not None and book.build.state != "ready") or not book.parts:
        raise HTTPException(409, "The draft isn't complete yet.")
    store.publish(book_id)
    return _book(book_id)


@router.get("/{book_id}", response_model=BookDetail)
async def get_book(book_id: int) -> BookDetail:
    return _book(book_id)


@router.delete("/{book_id}", status_code=204)
async def delete_book(book_id: int) -> None:
    builder.stop(book_id)
    if not store.delete(book_id):
        raise HTTPException(404, "Book not found")
