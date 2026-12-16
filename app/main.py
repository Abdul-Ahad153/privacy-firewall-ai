"""Application entrypoint. Run with: uvicorn app.main:app --reload"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from app.api.routes import router
from app.audit.database import init_db
from app.config import get_settings

_settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables on startup.
    init_db()
    yield


app = FastAPI(
    title=_settings.app_name,
    description="AI-powered PII detection, redaction, and audit layer for AI pipelines.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Bare domain hits redirect straight to the interactive API docs."""
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": _settings.app_name}


app.include_router(router)