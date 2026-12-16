"""Orchestrates the three detection layers into one deduplicated result set.

Different layers frequently flag the same span (regex and the LLM both catch an
email). We resolve overlaps by keeping the highest-confidence detection so each
character range is reported once, then derive an overall risk score.
"""
from __future__ import annotations

from typing import List

from app.detection import llm_detector, ner_detector, regex_detector
from app.models.schemas import Entity, EntityType

# Relative sensitivity weight per entity type, used for risk scoring.
_TYPE_WEIGHTS = {
    EntityType.SSN: 1.0,
    EntityType.CREDIT_CARD: 1.0,
    EntityType.EMAIL: 0.6,
    EntityType.PHONE: 0.6,
    EntityType.IP_ADDRESS: 0.5,
    EntityType.PERSON: 0.5,
    EntityType.LOCATION: 0.3,
    EntityType.ORG: 0.2,
    EntityType.DATE: 0.2,
    EntityType.OTHER: 0.3,
}


def _merge_overlaps(entities: List[Entity]) -> List[Entity]:
    """Keep the highest-confidence entity for each overlapping character span."""
    # Sort by confidence desc so the first entity wins a given region.
    ordered = sorted(entities, key=lambda e: e.confidence, reverse=True)
    kept: List[Entity] = []
    for candidate in ordered:
        if not any(candidate.overlaps(k) for k in kept):
            kept.append(candidate)
    # Return in document order for stable, readable output.
    return sorted(kept, key=lambda e: e.start)


def _risk_score(entities: List[Entity]) -> float:
    """Bounded 0..1 score that rises with count and sensitivity of findings."""
    if not entities:
        return 0.0
    weighted = sum(_TYPE_WEIGHTS.get(e.type, 0.3) * e.confidence for e in entities)
    # Saturating curve: a handful of high-sensitivity hits approaches 1.0.
    return round(min(1.0, weighted / (weighted + 2.0) * 2.0), 3)


def detect(text: str, use_llm: bool = False) -> tuple[List[Entity], float]:
    findings: List[Entity] = []
    findings.extend(regex_detector.detect(text))
    findings.extend(ner_detector.detect(text))
    if use_llm:
        findings.extend(llm_detector.detect(text))

    merged = _merge_overlaps(findings)
    return merged, _risk_score(merged)
