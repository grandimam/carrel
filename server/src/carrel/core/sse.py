"""Server-sent events for following a :class:`~carrel.core.jobs.Job`.

Events: ``delta`` ``{"text"}`` for each chunk, then exactly one of
``done`` (the job's result) or ``error`` ``{"message"}``.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import Response
from fastapi.responses import StreamingResponse

from .jobs import Job


def event(name: str, data: Any) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


async def _events(job: Job) -> AsyncIterator[str]:
    async for chunk in job.follow():
        yield event("delta", {"text": chunk})
    if job.error is not None:
        yield event("error", {"message": job.error})
    else:
        yield event("done", job.result or {})


def follow(job: Job | None) -> Response:
    """Stream ``job`` to the client; 204 when there is nothing to follow."""
    if job is None:
        return Response(status_code=204)
    return StreamingResponse(
        _events(job),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
