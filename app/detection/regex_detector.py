"""Layer 1: deterministic regex detection for structured identifiers.

Structured PII (emails, SSNs, cards) has rigid formats, so regex is both fast
and high-precision here. Where a format is ambiguous (credit cards), we add a
Luhn checksum gate to suppress false positives like plain 16-digit numbers.
"""
from __future__ import annotations

import re
from typing import List

from app.models.schemas import DetectionSource, Entity, EntityType

# Each pattern is (EntityType, compiled regex, base confidence).
_PATTERNS = [
    (
        EntityType.EMAIL,
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        0.99,
    ),
    (
        # Deliberately permissive: matches any SSN/ITIN-shaped number. A privacy
        # firewall should over-redact rather than let a sensitive ID slip through
        # on a strict validity check (ITINs legitimately start with 9).
        EntityType.SSN,
        re.compile(r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b"),
        0.97,
    ),
    (
        EntityType.PHONE,
        re.compile(
            r"(?<!\d)(?:\+?\d{1,2}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)"
        ),
        0.9,
    ),
    (
        EntityType.IP_ADDRESS,
        re.compile(
            r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d?\d)\b"
        ),
        0.95,
    ),
    (
        EntityType.CREDIT_CARD,
        re.compile(r"\b\d(?:[ -]?\d){12,18}\b"),
        0.85,
    ),
]


def _luhn_valid(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    checksum = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def detect(text: str) -> List[Entity]:
    entities: List[Entity] = []
    for etype, pattern, confidence in _PATTERNS:
        for match in pattern.finditer(text):
            value = match.group()
            # Credit cards only count if they pass the Luhn checksum.
            if etype is EntityType.CREDIT_CARD and not _luhn_valid(value):
                continue
            entities.append(
                Entity(
                    type=etype,
                    text=value,
                    start=match.start(),
                    end=match.end(),
                    source=DetectionSource.REGEX,
                    confidence=confidence,
                )
            )
    return entities