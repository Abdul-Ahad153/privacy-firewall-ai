"""Layer 2: spaCy NER for unstructured PII (names, locations, orgs, dates).

Regex can't catch a person's name — there's no pattern for "John Smith". A
statistical NER model handles this context-dependent PII. The model loads once
at import time and is reused across requests.
"""
from __future__ import annotations

from typing import List

import spacy

from app.config import get_settings
from app.models.schemas import DetectionSource, Entity, EntityType

_settings = get_settings()

# spaCy label -> our canonical EntityType.
_LABEL_MAP = {
    "PERSON": EntityType.PERSON,
    "GPE": EntityType.LOCATION,
    "LOC": EntityType.LOCATION,
    "ORG": EntityType.ORG,
    "DATE": EntityType.DATE,
}


def _load_model():
    try:
        return spacy.load(_settings.spacy_model)
    except OSError as exc:  # model not installed
        raise RuntimeError(
            f"spaCy model '{_settings.spacy_model}' is not installed. "
            f"Install it with: pip install "
            f"https://github.com/explosion/spacy-models/releases/download/"
            f"{_settings.spacy_model}-3.8.0/{_settings.spacy_model}-3.8.0-py3-none-any.whl"
        ) from exc


_NLP = _load_model()

# Trailing characters spaCy occasionally folds into a span's edge that aren't
# part of the actual entity (sentence-final punctuation, possessive markers).
_TRAILING_STRIP = ".,;:!?\"'’"


def _trim_span(text: str, start: int, end: int) -> tuple[str, int, int]:
    """Trim trailing punctuation/possessive markers, adjusting offsets to match."""
    span = text[start:end]
    # Drop a trailing possessive ('s or ’s) entirely, then any stray punctuation.
    for suffix in ("'s", "\u2019s"):
        if span.endswith(suffix):
            span = span[: -len(suffix)]
            end -= len(suffix)
            break
    trimmed = span.rstrip(_TRAILING_STRIP)
    end -= len(span) - len(trimmed)
    return trimmed, start, end


def detect(text: str) -> List[Entity]:
    doc = _NLP(text)
    entities: List[Entity] = []
    for ent in doc.ents:
        if ent.label_ not in _settings.ner_enabled_labels:
            continue
        clean_text, start, end = _trim_span(text, ent.start_char, ent.end_char)
        if not clean_text:
            continue
        etype = _LABEL_MAP.get(ent.label_, EntityType.OTHER)
        entities.append(
            Entity(
                type=etype,
                text=clean_text,
                start=start,
                end=end,
                source=DetectionSource.NER,
                # spaCy small model gives no calibrated score; use a fixed prior.
                confidence=0.75,
            )
        )
    return entities