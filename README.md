# Privacy Firewall for AI Pipelines

A middleware API that detects and redacts personal data before it reaches an AI model, and keeps an audit trail that never stores the raw input.

**Live API:** https://privacy-firewall-ai.onrender.com
**Interactive docs:** https://privacy-firewall-ai.onrender.com/docs

```bash
curl -X POST https://privacy-firewall-ai.onrender.com/scrub \
  -H "Content-Type: application/json" \
  -d '{"text": "Email me at john@x.io or call 415-555-2671"}'
```

Runs on Render's free tier, so the instance sleeps after 15 minutes idle. The first request after that takes 30 to 60 seconds to wake it up. Every request after that is fast, and the benchmark below shows exactly how fast.

## The problem

AI features leak personal data by accident, constantly. A support bot summarizes a ticket that contains a customer's email. A developer pastes a log into an LLM and it includes a stack trace with a token in it. None of this is malicious. It happens because nothing sits between the user's raw input and the model that receives it.

This project is that missing layer. It scans text, finds sensitive spans, replaces them with typed placeholders, and logs that the scrub happened without ever storing what was scrubbed.

## How it detects PII

Three layers, run together, merged into one result:

1. **Regex** catches anything with a fixed shape: emails, phone numbers, SSNs, IP addresses, and credit card numbers (validated against the Luhn checksum so a random 16-digit number doesn't get flagged as a card).
2. **spaCy NER** catches what regex can't, because there's no pattern for a person's name. It also finds locations, organizations, and dates.
3. **An optional LLM layer** catches context-dependent edge cases the first two miss. It's off by default and the whole pipeline degrades gracefully without it, no API key required.

When two layers flag the same span, the higher-confidence detection wins, so nothing gets redacted twice or reported twice.

```
Raw text
   |
   v
Regex + spaCy NER + optional LLM  ->  merge on confidence
   |
   v
Redaction  ->  [REDACTED_EMAIL] or masked (j****@***)
   |
   v
Clean text  ->  safe to send to any downstream model
   |
   v
Audit log  ->  SHA-256 hash of input, never the input itself
```

Full reasoning behind these choices, including what I'd change with more time, is in [CASE_STUDY.md](CASE_STUDY.md).

## Measured accuracy, not a guess

I built a 31-case labeled benchmark and ran it against the live deployment, not just the test suite. The script is in `benchmarks/` and anyone can re-run it against the URL above.

| Metric              | Value  |
| ------------------- | ------ |
| F1 score            | 86%    |
| Precision           | 75%    |
| Recall              | 100%   |
| Mean latency (warm) | 139 ms |
| P95 latency         | 177 ms |

Every remaining false positive traces back to one pattern: spaCy's DATE label firing on relative-time words like "tomorrow" and "Friday," and its ORG label firing on short all-caps terms like "SSN" or "API." That's a real, named limitation of the pretrained model, not noise, and it's the first thing I'd fix with more time.

```bash
pip install httpx
python benchmarks/run_benchmark.py --url https://privacy-firewall-ai.onrender.com
```

## Stack

| Layer          | Choice                                 |
| -------------- | -------------------------------------- |
| Backend        | Python 3.12, FastAPI                   |
| NLP            | spaCy (`en_core_web_sm`)               |
| LLM (optional) | Any OpenAI-compatible endpoint         |
| Storage        | SQLAlchemy over SQLite, Postgres-ready |
| Dashboard      | Streamlit                              |
| Deployment     | Docker, Render                         |

## Run it locally

```bash
pip install -r requirements.txt
pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl

uvicorn app.main:app --reload
# http://localhost:8000/docs

streamlit run dashboard/app.py
# http://localhost:8501 (separate terminal)
```

Or with Docker:

```bash
docker compose up --build
```

Deploy your own copy for free using the included `render.yaml`: on Render, **New + -> Blueprint -> connect this repo -> Apply.** No card required.

## API

**`POST /scrub`** processes one piece of text.

```json
{ "text": "Email john@x.io, SSN 123-45-6789", "use_llm": false, "mask": false }
```

returns

```json
{
  "clean_text": "Email [REDACTED_EMAIL], SSN [REDACTED_SSN]",
  "entities": [
    {
      "type": "EMAIL",
      "text": "john@x.io",
      "confidence": 0.99,
      "source": "regex"
    }
  ],
  "entity_counts": { "EMAIL": 1, "SSN": 1 },
  "risk_score": 0.86,
  "audit_id": 1
}
```

**`POST /scrub/batch`** processes 1 to 100 items in one call and returns aggregate risk (`max_risk`, `mean_risk`) alongside every individual result.

**`POST /scrub/stream`** takes the same input as batch but streams back newline-delimited JSON, one result per line, as each item finishes. Built for pipelines that want to start consuming results before the whole batch completes.

**`GET /audit?limit=50&offset=0`** returns recent scrub records. The raw input is never stored, only its SHA-256 hash, the cleaned output, and metadata.

**`GET /health`** liveness probe.

## Testing

```bash
pytest -q
```

20 tests across regex detection, the merge and redaction pipeline, and full API integration.

## Layout

```
app/
  detection/   regex_detector, ner_detector, llm_detector, pipeline (merge + risk score)
  redaction/   redactor (token replacement + masking)
  audit/       database (SQLAlchemy), logger (hash + persist)
  api/         routes for /scrub, /scrub/batch, /scrub/stream, /audit
  models/      Pydantic schemas
  config.py    settings
  main.py      app entrypoint
dashboard/     Streamlit UI: before/after view, entity highlights, audit viewer
benchmarks/    labeled test set + precision/recall/latency script
tests/         pytest suite
examples/      minimal client script
```

## What I'd build next

- Reversible tokenization behind an encrypted vault, so an authorized agent could re-identify a redacted field when a real workflow needs it
- Per-tenant redaction policies instead of one global ruleset
- A tighter DATE detector, since relative-time words are the entire false-positive story right now
- Rate limiting and basic auth before this touches anything that isn't a demo

## License

MIT
