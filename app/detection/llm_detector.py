"""Layer 3: optional LLM layer for edge cases regex + NER miss.

Catches context-dependent PII the other layers overlook: account numbers phrased
in prose, unusual name formats, mixed-language identifiers, etc. It's strictly
additive and fully optional — with no API key configured, `detect()` returns an
empty list and the pipeline runs on layers 1 and 2 alone.
"""
from __future__ import annotations

import json
import logging
from typing import List

import httpx

from app.config import get_settings
from app.models.schemas import DetectionSource, Entity, EntityType

logger = logging.getLogger(__name__)
_settings = get_settings()

_SYSTEM_PROMPT = (
    "You are a strict PII detection engine. Given a text, return ONLY a JSON array "
    "of objects with keys 'type' and 'text'. 'type' must be one of: EMAIL, PHONE, "
    "SSN, CREDIT_CARD, IP_ADDRESS, PERSON, LOCATION, ORG, DATE, OTHER. 'text' must be "
    "an exact substring of the input. Return [] if none. No prose, no markdown."
)


def _is_configured() -> bool:
    return bool(_settings.llm_api_key) and _settings.llm_provider != "none"


def _call_openai_compatible(text: str) -> str:
    url = f"{_settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {_settings.llm_api_key}"}
    payload = {
        "model": _settings.llm_model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
    }
    resp = httpx.post(url, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _parse_and_locate(raw: str, text: str) -> List[Entity]:
    """Parse the LLM's JSON and map each reported span back to char offsets."""
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        items = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("LLM returned non-JSON output; skipping LLM layer.")
        return []

    entities: List[Entity] = []
    for item in items if isinstance(items, list) else []:
        value = str(item.get("text", ""))
        if not value:
            continue
        try:
            etype = EntityType(str(item.get("type", "OTHER")).upper())
        except ValueError:
            etype = EntityType.OTHER
        start = text.find(value)
        if start == -1:  # LLM hallucinated a span not in the text
            continue
        entities.append(
            Entity(
                type=etype,
                text=value,
                start=start,
                end=start + len(value),
                source=DetectionSource.LLM,
                confidence=0.8,
            )
        )
    return entities


def detect(text: str) -> List[Entity]:
    if not _is_configured():
        return []
    try:
        raw = _call_openai_compatible(text)
    except Exception as exc:  # network/auth/rate-limit — never break the pipeline
        logger.warning("LLM layer failed, continuing without it: %s", exc)
        return []
    return _parse_and_locate(raw, text)
