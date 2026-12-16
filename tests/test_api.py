"""Integration tests for the HTTP API using a temporary SQLite database."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_scrub_redacts_and_returns_metadata(client):
    r = client.post("/scrub", json={"text": "email me at test@example.com"})
    assert r.status_code == 200
    body = r.json()
    assert "test@example.com" not in body["clean_text"]
    assert body["entity_counts"].get("EMAIL") == 1
    assert body["audit_id"] is not None


def test_scrub_rejects_empty_text(client):
    assert client.post("/scrub", json={"text": ""}).status_code == 422


def test_audit_endpoint_returns_records(client):
    client.post("/scrub", json={"text": "ssn 078-05-1120"})
    records = client.get("/audit?limit=5").json()
    assert isinstance(records, list)
    assert len(records) >= 1
    # Raw input must never be echoed back in the audit trail.
    assert all("input_hash" in rec and len(rec["input_hash"]) == 64 for rec in records)


def test_scrub_batch(client):
    r = client.post(
        "/scrub/batch",
        json={"items": [
            {"text": "email a@b.io"},
            {"text": "ssn 123-45-6789"},
            {"text": "nothing sensitive here"},
        ]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    assert len(body["results"]) == 3
    assert 0.0 <= body["mean_risk"] <= body["max_risk"] <= 1.0
    assert "a@b.io" not in body["results"][0]["clean_text"]


def test_scrub_batch_rejects_empty_list(client):
    assert client.post("/scrub/batch", json={"items": []}).status_code == 422


def test_scrub_stream_returns_ndjson(client):
    import json as _json

    r = client.post(
        "/scrub/stream",
        json={"items": [{"text": "email a@b.io"}, {"text": "call 415-555-2671"}]},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/x-ndjson")
    lines = [ln for ln in r.text.strip().split("\n") if ln]
    assert len(lines) == 2
    first = _json.loads(lines[0])
    assert "a@b.io" not in first["clean_text"]
