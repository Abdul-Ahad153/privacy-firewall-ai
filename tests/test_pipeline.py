"""Tests for the detection pipeline (merge + risk) and redaction engine."""
from app.detection import pipeline
from app.detection.pipeline import _merge_overlaps, _risk_score
from app.models.schemas import DetectionSource, Entity, EntityType
from app.redaction import redactor


def _ent(start, end, conf, etype=EntityType.EMAIL, src=DetectionSource.REGEX):
    return Entity(type=etype, text="x" * (end - start), start=start, end=end, source=src, confidence=conf)


def test_merge_keeps_highest_confidence_on_overlap():
    low = _ent(0, 10, 0.5, src=DetectionSource.NER)
    high = _ent(0, 10, 0.99, src=DetectionSource.REGEX)
    merged = _merge_overlaps([low, high])
    assert len(merged) == 1
    assert merged[0].confidence == 0.99


def test_merge_keeps_disjoint_entities():
    a = _ent(0, 5, 0.9)
    b = _ent(10, 15, 0.9)
    assert len(_merge_overlaps([a, b])) == 2


def test_risk_score_bounds():
    assert _risk_score([]) == 0.0
    score = _risk_score([_ent(0, 5, 1.0, EntityType.SSN)])
    assert 0.0 < score <= 1.0


def test_pipeline_detects_and_scores():
    entities, risk = pipeline.detect("email john@x.io ssn 123-45-6789", use_llm=False)
    found = {e.type for e in entities}
    assert EntityType.EMAIL in found
    assert EntityType.SSN in found
    assert risk > 0.5


def test_redaction_token_mode():
    text = "mail a@b.io"
    entities, _ = pipeline.detect(text)
    out = redactor.redact(text, entities)
    assert "a@b.io" not in out
    assert "[REDACTED_EMAIL]" in out


def test_redaction_preserves_non_pii():
    text = "hello world a@b.io done"
    entities, _ = pipeline.detect(text)
    out = redactor.redact(text, entities)
    assert out.startswith("hello world ")
    assert out.endswith(" done")
