"""Redaction engine: rewrites the input so no raw PII reaches downstream models.

Two modes:
- Token replacement (default): each span becomes a typed placeholder like
  [REDACTED_EMAIL]. Preferred for AI pipelines — it signals the *shape* of the
  removed data to the model without leaking any of it.
- Masking: preserves partial structure (j****@***.com) for human review UIs.

Redaction always works back-to-front so earlier offsets stay valid as we edit.
"""
from __future__ import annotations

from typing import List

from app.models.schemas import Entity, EntityType


def _mask(value: str, etype: EntityType) -> str:
    if etype is EntityType.EMAIL and "@" in value:
        local, _, domain = value.partition("@")
        head = local[0] if local else ""
        return f"{head}{'*' * max(len(local) - 1, 1)}@***"
    if len(value) <= 4:
        return "*" * len(value)
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


def redact(text: str, entities: List[Entity], mask: bool = False) -> str:
    # Edit from the end so each replacement doesn't shift earlier offsets.
    for ent in sorted(entities, key=lambda e: e.start, reverse=True):
        replacement = _mask(ent.text, ent.type) if mask else f"[REDACTED_{ent.type.value}]"
        text = text[: ent.start] + replacement + text[ent.end :]
    return text
