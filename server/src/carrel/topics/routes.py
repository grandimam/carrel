"""HTTP routes for a topic's page. Pages are written in the background; follow them on /stream."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from ..books import store as books
from ..core import sse
from ..core.claude import ClaudeError
from ..core.jobs import Job, jobs
from ..threads import store as threads
from . import store, writer
from .schemas import ReadIn, TopicDetail, TopicPage

router = APIRouter(prefix="/api/topics", tags=["topics"])


def _key(topic_id: int) -> str:
    return f"topic:{topic_id}"


def _page(topic_id: int) -> TopicPage:
    topic = store.get(topic_id)
    if topic is None:
        raise HTTPException(404, "Topic not found")
    return topic


@router.get("/{topic_id}", response_model=TopicDetail)
async def get_topic(topic_id: int) -> TopicDetail:
    page = _page(topic_id)
    return TopicDetail(
        **page.model_dump(),
        threads=threads.list_for_topic(topic_id),
        writing=jobs.is_running(_key(topic_id)),
    )


@router.post("/{topic_id}/write", status_code=202)
async def write_page(topic_id: int, rewrite: bool = False) -> dict:
    """Start writing the page (or a new version of it). Follow progress on /stream."""
    page = _page(topic_id)
    if page.book_status != "active":
        raise HTTPException(409, "Add the book to your library before reading it.")
    if page.content is not None and not rewrite:
        raise HTTPException(409, "This page is already written.")

    async def work(job: Job) -> dict:
        book = books.get(page.book_id)
        topic = store.get(topic_id)
        if book is None or topic is None:
            raise ClaudeError("This page no longer exists.")
        parts: list[str] = []
        async for chunk in writer.write(book, topic):
            parts.append(chunk)
            await job.push(chunk)
        content = "".join(parts).strip()
        if not content:
            raise ClaudeError("The page came back empty. Try again.")
        store.save_page(topic_id, content)
        return {"topic_id": topic_id}

    jobs.start(_key(topic_id), work)
    return {"writing": True}


@router.delete("/{topic_id}/write", status_code=204)
async def stop_writing(topic_id: int) -> None:
    """Stop writing the page. Nothing is saved; it can be written again later."""
    _page(topic_id)
    if not jobs.cancel(_key(topic_id)):
        raise HTTPException(409, "This page isn't being written.")


@router.get("/{topic_id}/stream")
async def follow_page(topic_id: int) -> Response:
    return sse.follow(jobs.get(_key(topic_id)))


@router.post("/{topic_id}/visit", status_code=204)
async def visit(topic_id: int) -> None:
    """Remember this as the reader's place in the book."""
    page = _page(topic_id)
    books.mark_opened(page.book_id, topic_id)


@router.put("/{topic_id}/read", status_code=204)
async def set_read(topic_id: int, body: ReadIn) -> None:
    _page(topic_id)
    store.set_read(topic_id, body.read)
