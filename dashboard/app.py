"""Streamlit dashboard for the Privacy Firewall.

Run the API first (uvicorn app.main:app), then:  streamlit run dashboard/app.py
The dashboard talks to the API over HTTP, so it demonstrates the same
integration path a real client team would use.
"""
from __future__ import annotations

import html
import os

import httpx
import streamlit as st

API_URL = os.getenv("FIREWALL_API_URL", "http://localhost:8000")

# Distinct highlight colour per entity type for the before/after view.
_COLORS = {
    "EMAIL": "#fde68a",
    "PHONE": "#bfdbfe",
    "SSN": "#fecaca",
    "CREDIT_CARD": "#fca5a5",
    "IP_ADDRESS": "#c7d2fe",
    "PERSON": "#bbf7d0",
    "LOCATION": "#a7f3d0",
    "ORG": "#e9d5ff",
    "DATE": "#e5e7eb",
    "OTHER": "#f5d0fe",
}

st.set_page_config(page_title="Privacy Firewall", page_icon="🛡️", layout="wide")
st.title("🛡️ Privacy Firewall for AI Pipelines")
st.caption("Detect, redact, and audit sensitive data before it reaches downstream AI models.")


def highlight(text: str, entities: list[dict]) -> str:
    """Wrap each detected span in a coloured badge, editing back-to-front."""
    for ent in sorted(entities, key=lambda e: e["start"], reverse=True):
        color = _COLORS.get(ent["type"], "#f5d0fe")
        badge = (
            f'<span style="background:{color};border-radius:4px;padding:1px 4px;" '
            f'title="{ent["type"]} · {ent["confidence"]:.0%} · {ent["source"]}">'
            f'{html.escape(ent["text"])}</span>'
        )
        text = text[: ent["start"]] + badge + text[ent["end"] :]
    return text.replace("\n", "<br>")


tab_scrub, tab_audit = st.tabs(["Scrub", "Audit Log"])

with tab_scrub:
    col_opts1, col_opts2 = st.columns(2)
    use_llm = col_opts1.checkbox("Use LLM layer (requires API key)", value=False)
    mask = col_opts2.checkbox("Mask instead of tokenize", value=False)

    text = st.text_area(
        "Input text",
        height=160,
        value="Hi, I'm John Smith from Boston. Email john.smith@example.com "
        "or call (617) 555-0143. SSN 123-45-6789.",
    )

    if st.button("Scrub", type="primary"):
        try:
            resp = httpx.post(
                f"{API_URL}/scrub",
                json={"text": text, "use_llm": use_llm, "mask": mask},
                timeout=60,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            st.error(f"Could not reach API at {API_URL}. Is uvicorn running?\n\n{exc}")
        else:
            risk = data["risk_score"]
            st.metric("Risk score", f"{risk:.2f}", help="0 = clean, 1 = highly sensitive")
            st.progress(risk)

            left, right = st.columns(2)
            with left:
                st.subheader("Before")
                st.markdown(
                    f'<div style="line-height:1.9">{highlight(text, data["entities"])}</div>',
                    unsafe_allow_html=True,
                )
            with right:
                st.subheader("After")
                st.code(data["clean_text"], language=None)

            if data["entity_counts"]:
                st.subheader("Detected entities")
                st.bar_chart(data["entity_counts"])
                st.dataframe(
                    [
                        {
                            "type": e["type"],
                            "text": e["text"],
                            "confidence": round(e["confidence"], 2),
                            "source": e["source"],
                        }
                        for e in data["entities"]
                    ],
                    use_container_width=True,
                )
            else:
                st.info("No PII detected.")

with tab_audit:
    st.subheader("Recent audit records")
    st.caption("Raw input is never stored — only a SHA-256 hash and the cleaned output.")
    if st.button("Refresh log"):
        st.rerun()
    try:
        records = httpx.get(f"{API_URL}/audit?limit=100", timeout=30).json()
        if records:
            st.dataframe(records, use_container_width=True)
        else:
            st.info("No audit records yet. Scrub something first.")
    except Exception as exc:
        st.error(f"Could not load audit log from {API_URL}.\n\n{exc}")
