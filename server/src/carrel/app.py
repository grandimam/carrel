"""The FastAPI app: domain routers, a shared-secret check, and CORS for the Electron renderer."""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .books import store as books_store
from .books.routes import router as books_router
from .core import db
from .core.config import settings
from .library.routes import router as library_router
from .search.routes import router as search_router
from .threads import store as threads_store
from .threads.routes import router as threads_router
from .topics.routes import router as topics_router

# Order matters only for readability: threads reference topics.
SCHEMAS = [books_store.SCHEMA, threads_store.SCHEMA]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.init(SCHEMAS)
    books_store.fail_interrupted_builds()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Carrel", version=__version__, lifespan=lifespan)

    for router in (library_router, books_router, topics_router, threads_router, search_router):
        app.include_router(router)

    @app.get("/api/health")
    async def health() -> dict:
        return {"ok": True, "version": __version__, "model": settings.model}

    @app.middleware("http")
    async def require_token(request: Request, call_next):  # type: ignore[no-untyped-def]
        # The Electron shell spawns the server with a random token and hands it
        # only to its own renderer, so other local processes and web pages can't
        # use the API.
        if settings.token and request.method != "OPTIONS":
            supplied = request.headers.get("authorization", "").removeprefix("Bearer ")
            if not secrets.compare_digest(supplied, settings.token):
                return JSONResponse({"detail": "Unauthorized"}, status_code=401)
        return await call_next(request)

    # Added last so it wraps the token check and preflight requests pass.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app
