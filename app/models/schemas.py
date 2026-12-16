"""Pydantic schemas shared across the detection, redaction, and API layers."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class EntityType(str, Enum):
    """Canonical set of PII entity types the firewall understands."""

    EMAIL = "EMAIL"
    PHONE = "PHONE"
    SSN = "SSN"
    CREDIT_CARD = "CREDIT_CARD"
    IP_ADDRESS = "IP_ADDRESS"
    PERSON = "PERSON"
    LOCATION = "LOCATION"
    ORG = "ORG"
    DATE = "DATE"
    OTHER = "OTHER"


class DetectionSource(str, Enum):
    """Which layer produced a given detection."""

    REGEX = "regex"
    NER = "ner"
    LLM = "llm"


class Entity(BaseModel):
    """A single detected span of sensitive data."""

    type: EntityType
    text: str
    start: int = Field(..., description="Start character offset in the original input.")
    end: int = Field(..., description="End character offset (exclusive).")
    source: DetectionSource
    confidence: float = Field(..., ge=0.0, le=1.0)

    def overlaps(self, other: "Entity") -> bool:
        return self.start < other.end and other.start < self.end


class ScrubRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Raw text to scrub.")
    use_llm: bool = Field(
        default=False,
        description="Enable the optional LLM verification/augmentation layer.",
    )
    mask: bool = Field(
        default=False,
        description="If true, mask characters (e.g. j****@***) instead of token replacement.",
    )


class ScrubResponse(BaseModel):
    original_length: int
    clean_text: str
    entities: List[Entity]
    entity_counts: dict[str, int]
    risk_score: float = Field(..., ge=0.0, le=1.0)
    audit_id: Optional[int] = None


class BatchScrubRequest(BaseModel):
    items: List[ScrubRequest] = Field(
        ..., min_length=1, max_length=100, description="1–100 items to scrub in one call."
    )


class BatchScrubResponse(BaseModel):
    count: int
    max_risk: float = Field(..., ge=0.0, le=1.0, description="Highest risk score in the batch.")
    mean_risk: float = Field(..., ge=0.0, le=1.0, description="Average risk score across the batch.")
    results: List[ScrubResponse]


class AuditRecord(BaseModel):
    id: int
    created_at: datetime
    input_hash: str
    clean_text: str
    entity_count: int
    entity_types: List[str]
    risk_score: float
    llm_used: bool

    model_config = ConfigDict(from_attributes=True)
