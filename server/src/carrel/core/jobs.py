"""Background generation that outlives the request that started it.

Writing a page or a tutor reply takes a while. The work runs as an asyncio
task keyed by what it writes ("topic:7", "thread:3"); any number of clients can
follow it and replay what has been written so far. Leaving the page doesn't
cancel the work, and coming back reattaches to it; :meth:`Jobs.cancel` stops it. A finished job stays
visible for a short grace period so a client that attaches late still sees how
it ended.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from .claude import ClaudeError

log = logging.getLogger(__name__)

GRACE_SECONDS = 60.0
STOPPED = "Stopped."


class Job:
    def __init__(self, key: str) -> None:
        self.key = key
        self.chunks: list[str] = []
        self.done = False
        self.error: str | None = None
        self.result: dict[str, Any] | None = None
        self._changed = asyncio.Condition()

    @property
    def running(self) -> bool:
        return not self.done

    async def push(self, text: str) -> None:
        async with self._changed:
            self.chunks.append(text)
            self._changed.notify_all()

    async def finish(self, *, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        async with self._changed:
            self.result, self.error, self.done = result, error, True
            self._changed.notify_all()

    async def follow(self) -> AsyncIterator[str]:
        """Yield every chunk from the start, then new ones until the job ends."""
        seen = 0
        while True:
            async with self._changed:
                await self._changed.wait_for(lambda: seen < len(self.chunks) or self.done)
                fresh, seen, finished = self.chunks[seen:], len(self.chunks), self.done
            for chunk in fresh:
                yield chunk
            if finished:
                return


Work = Callable[[Job], Awaitable[dict[str, Any] | None]]


class Jobs:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}

    def get(self, key: str) -> Job | None:
        return self._jobs.get(key)

    def is_running(self, key: str) -> bool:
        job = self._jobs.get(key)
        return job is not None and job.running

    def start(self, key: str, work: Work) -> Job:
        """Start ``work`` under ``key`` unless a job for it is already running."""
        existing = self._jobs.get(key)
        if existing is not None and existing.running:
            return existing
        job = Job(key)
        self._jobs[key] = job

        async def run() -> None:
            try:
                await job.finish(result=await work(job))
            except asyncio.CancelledError:
                await job.finish(error=STOPPED)
                raise
            except ClaudeError as exc:
                await job.finish(error=str(exc))
            except Exception:
                log.exception("job %s failed", key)
                await job.finish(error="Something went wrong while writing. Try again.")
            finally:
                asyncio.get_running_loop().call_later(GRACE_SECONDS, self._forget, job)

        task = asyncio.create_task(run(), name=f"job:{key}")
        self._tasks[key] = task
        task.add_done_callback(lambda done: self._tasks.pop(key, None) if self._tasks.get(key) is done else None)
        return job

    def cancel(self, key: str) -> bool:
        """Stop the running job under ``key``. Returns whether there was one."""
        task = self._tasks.get(key)
        if task is None or task.done():
            return False
        task.cancel()
        return True

    def _forget(self, job: Job) -> None:
        if self._jobs.get(job.key) is job:
            del self._jobs[job.key]


jobs = Jobs()
