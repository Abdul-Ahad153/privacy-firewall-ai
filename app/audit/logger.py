"""Audit logging: persist a tamper-evident, privacy-preserving trail per request."""
from __future__ import annotations

import hashlib
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.database import AuditLog
from app.models.schemas import Entity


def _hash_input(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record_scrub(
    session: Session,
    *,
    original_text: str,
    clean_text: str,
    entities: List[Entity],
    risk_score: float,
    llm_used: bool,
) -> AuditLog:
    entry = AuditLog(
        input_hash=_hash_input(original_text),
        clean_text=clean_text,
        entity_count=len(entities),
        entity_types=sorted({e.type.value for e in entities}),
        risk_score=risk_score,
        llm_used=llm_used,
    )
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def list_audits(session: Session, limit: int = 50, offset: int = 0) -> List[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    return list(session.scalars(stmt).all())
