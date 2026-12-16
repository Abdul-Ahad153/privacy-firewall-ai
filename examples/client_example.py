"""Minimal client showing how a downstream team integrates the firewall.

Start the API (uvicorn app.main:app), then:  python examples/client_example.py
"""
import httpx

API = "http://localhost:8000"

SAMPLE = (
    "Customer Maria Garcia (maria.garcia@email.com, 312-555-8890) reported an "
    "issue. Her account SSN 987-65-4320 was referenced in ticket #4471."
)


def main() -> None:
    resp = httpx.post(f"{API}/scrub", json={"text": SAMPLE}, timeout=60)
    resp.raise_for_status()
    data = resp.json()

    print("Risk score:", data["risk_score"])
    print("Entity counts:", data["entity_counts"])
    print("\nSafe text to send downstream:\n ", data["clean_text"])


if __name__ == "__main__":
    main()
