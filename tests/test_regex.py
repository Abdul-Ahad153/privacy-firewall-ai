"""Tests for the deterministic regex detection layer."""
from app.detection import regex_detector
from app.models.schemas import EntityType


def _types(text):
    return {e.type for e in regex_detector.detect(text)}


def test_detects_email():
    assert EntityType.EMAIL in _types("reach me at a.b_c@sub.example.co.uk")


def test_detects_ssn():
    assert EntityType.SSN in _types("SSN: 123-45-6789")


def test_detects_phone_various_formats():
    for phone in ["(617) 555-0143", "617-555-0143", "+1 617 555 0143"]:
        assert EntityType.PHONE in _types(phone), phone


def test_detects_ip():
    assert EntityType.IP_ADDRESS in _types("host at 10.0.0.255")


def test_valid_credit_card_passes_luhn():
    # 4111 1111 1111 1111 is a standard Luhn-valid test number.
    assert EntityType.CREDIT_CARD in _types("card 4111 1111 1111 1111")


def test_invalid_card_rejected_by_luhn():
    # 16 digits but fails the checksum -> should not be flagged as a card.
    assert EntityType.CREDIT_CARD not in _types("id 1234 5678 9012 3456")


def test_offsets_are_exact():
    text = "email test@x.io here"
    ent = regex_detector.detect(text)[0]
    assert text[ent.start : ent.end] == ent.text
