"""HTTP routes for threads. Replies are written in the background; follow them on /stream."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from ..books import store as books
from ..core import sse
from ..core.claude import ClaudeError
from ..core.jobs import Job, jobs
from ..topics import store as topics
from . import store, tutor
from .schemas import MessageIn, ThreadDetail, ThreadIn, ThreadSummary

router = APIRouter(prefix="/api", tags=["threads"])


def _key(thread_id: int) -> str:
    return f"thread:{thread_id}"


def _thread(thread_id: int) -> ThreadDetail:
    thread = store.get(thread_id, pending=jobs.is_running(_key(thread_id)))
    if thread is None:
        raise HTTPException(404, "Thread not found")
    return thread


def _start_reply(thread_id: int) -> None:
    async def work(job: Job) -> dict:
        thread = store.get(thread_id)
        if thread is None:
            raise ClaudeError("This thread was deleted.")
        topic = topics.get(thread.topic_id)
        book = books.get(thread.book_id)
        if topic is None or book is None:
            raise ClaudeError("This thread's page no longer exists.")
        parts: list[str] = []
        async for chunk in tutor.reply(book, topic, thread.quote, thread.messages):
            parts.append(chunk)
            await job.push(chunk)
        text = "".join(parts).strip()
        if not text:
            raise ClaudeError("The tutor returned an empty reply. Try again.")
        message = store.add_message(thread_id, "assistant", text)
        return {"message": message.model_dump()}

    jobs.start(_key(thread_id), work)


@router.post("/topics/{topic_id}/threads", response_model=ThreadDetail, status_code=201)
async def start_thread(topic_id: int, body: ThreadIn) -> ThreadDetail:
    """Open a thread with its first question; the tutor starts answering at once."""
    if topics.get(topic_id) is None:
        raise HTTPException(404, "Topic not found")
    thread_id = store.create(topic_id, body.quote, body.content)
    _start_reply(thread_id)
    return _thread(thread_id)


@router.get("/threads", response_model=list[ThreadSummary])
async def list_threads() -> list[ThreadSummary]:
    return store.list_recent()


@router.get("/threads/{thread_id}", response_model=ThreadDetail)
async def get_thread(thread_id: int) -> ThreadDetail:
    return _thread(thread_id)


@router.post("/threads/{thread_id}/messages", response_model=ThreadDetail)
async def ask(thread_id: int, body: MessageIn) -> ThreadDetail:
    _thread(thread_id)
    if jobs.is_running(_key(thread_id)):
        raise HTTPException(409, "The tutor is still answering.")
    store.add_message(thread_id, "user", body.content)
    _start_reply(thread_id)
    return _thread(thread_id)


@router.post("/threads/{thread_id}/respond", response_model=ThreadDetail)
async def respond(thread_id: int) -> ThreadDetail:
    """Retry the tutor's reply to the last question, after a failure."""
    thread = _thread(thread_id)
    if not thread.pending and thread.messages and thread.messages[-1].role == "user":
        _start_reply(thread_id)
    return _thread(thread_id)


@router.get("/threads/{thread_id}/stream")
async def follow_reply(thread_id: int) -> Response:
    return sse.follow(jobs.get(_key(thread_id)))


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: int) -> None:
    if not store.delete(thread_id):
        raise HTTPException(404, "Thread not found")
