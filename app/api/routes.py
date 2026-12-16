"""HTTP API.

Endpoints:
    POST /scrub         single text  -> redacted result
    POST /scrub/batch   many texts   -> list of results (bounded, 1-100)
    POST /scrub/stream  many texts   -> NDJSON stream, one result per line
    GET  /audit         compliance trail
    GET  /health        liveness probe
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Iterator, List

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.audit import logger as audit_logger
from app.audit.database import SessionLocal
from app.detection import pipeline
from app.models.schemas import (
    AuditRecord,
    BatchScrubRequest,
    BatchScrubResponse,
    ScrubRequest,
    ScrubResponse,
)
from app.redaction import redactor

router = APIRouter()


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _process_one(payload: ScrubRequest, session: Session) -> ScrubResponse:
    """Core scrub logic shared by the single, batch, and streaming endpoints."""
    entities, risk = pipeline.detect(payload.text, use_llm=payload.use_llm)
    clean_text = redactor.redact(payload.text, entities, mask=payload.mask)

    entry = audit_logger.record_scrub(
        session,
        original_text=payload.text,
        clean_text=clean_text,
        entities=entities,
        risk_score=risk,
        llm_used=payload.use_llm,
    )

    counts = Counter(e.type.value for e in entities)
    return ScrubResponse(
        original_length=len(payload.text),
        clean_text=clean_text,
        entities=entities,
        entity_counts=dict(counts),
        risk_score=risk,
        audit_id=entry.id,
    )


@router.post("/scrub", response_model=ScrubResponse, tags=["scrub"])
def scrub(payload: ScrubRequest, session: Session = Depends(get_session)) -> ScrubResponse:
    """Detect PII in a single input, redact it, and log an audit record."""
    return _process_one(payload, session)


@router.post("/scrub/batch", response_model=BatchScrubResponse, tags=["scrub"])
def scrub_batch(
    payload: BatchScrubRequest, session: Session = Depends(get_session)
) -> BatchScrubResponse:
    """Scrub 1–100 items in one request. Returns all results plus risk aggregates."""
    results = [_process_one(item, session) for item in payload.items]
    risks = [r.risk_score for r in results]
    return BatchScrubResponse(
        count=len(results),
        max_risk=max(risks) if risks else 0.0,
        mean_risk=round(sum(risks) / len(risks), 3) if risks else 0.0,
        results=results,
    )


@router.post("/scrub/stream", tags=["scrub"])
def scrub_stream(payload: BatchScrubRequest) -> StreamingResponse:
    """Stream results as newline-delimited JSON (NDJSON).

    Each input yields one JSON line as soon as it's processed, so a client can
    start consuming results without waiting for the whole batch — the right shape
    for high-throughput ingestion pipelines. Uses its own DB session because the
    generator outlives the request-scoped dependency.
    """

    def generate() -> Iterator[str]:
        session = SessionLocal()
        try:
            for item in payload.items:
                result = _process_one(item, session)
                yield result.model_dump_json() + "\n"
        finally:
            session.close()

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@router.get("/audit", response_model=List[AuditRecord], tags=["audit"])
def audit(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
) -> List[AuditRecord]:
    """Return recent audit records (newest first). Raw input is never stored."""
    return audit_logger.list_audits(session, limit=limit, offset=offset)
