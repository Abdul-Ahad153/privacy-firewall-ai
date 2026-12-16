# Case Study: Privacy Firewall for AI Pipelines

## The problem

Once text reaches a third-party model, you cannot take it back. That's the whole issue. Teams shipping AI features push raw user input, support tickets, chat logs, form submissions, straight into models they don't own or control. That input regularly contains PII: emails, phone numbers, SSNs, card numbers, names. There is no undo button once it's left your infrastructure, which turns an accidental data-handling mistake into a permanent one, and creates real exposure under GDPR, CCPA, and adjacent compliance frameworks.

Teams need a layer that sits between the user and the model, one that strips sensitive data out before it ever leaves the trust boundary, without adding so much friction that nobody uses it.

## What I built

A middleware API with three cooperating detection layers, a redaction engine, and an audit log that proves a scrub happened without recording what was scrubbed.

**Regex** handles anything with a fixed shape: emails, phone numbers, SSNs, IP addresses, credit cards. Credit cards pass through a Luhn checksum before being flagged, so an arbitrary 16-digit number in an invoice doesn't get treated as a card. This layer is fast, cheap, and close to 100% precise on the patterns it targets, which is exactly why it should handle everything it can before anything more expensive gets involved.

**spaCy NER** exists because regex has a hard ceiling. There is no pattern for "John Smith." Names, locations, and organizations require a model that understands context, not just character shape. This is the layer that finds what regex structurally cannot.

**An optional LLM layer** catches whatever the first two miss, phrased account numbers, unusual formats, context that only a language model would catch. It's opt-in and the system runs correctly without it: no key, no LLM calls, same pipeline. I didn't want the core product to depend on an external API staying up or a bill accumulating on every request.

Outputs from all three merge into one list. When two layers flag the same span, the highest-confidence detection wins, so nothing is redacted or reported twice for the same text.

## Design decisions that mattered

**Layering instead of one model for everything.** Running an LLM over every request would work, but it's slower and costs money per call for problems regex solves instantly and for free. The layered approach spends compute where compute is actually needed and skips it everywhere else. This is the same reasoning behind caching and index lookups: don't do expensive work when cheap work gives you the same answer.

**Confidence-based merge.** Two detectors will sometimes flag the same text. Rather than special-casing every possible overlap, I resolve it once, generically: keep whichever detection has the higher confidence, drop the rest. Simple rule, no edge cases to maintain.

**Over-redaction as the safe default.** spaCy occasionally tags the literal word "SSN" as an organization, or catches "tomorrow" as a date. That's a false positive in the strict sense, but for a privacy tool, flagging one extra harmless word costs nothing. Missing one real SSN costs everything. I designed the system to fail toward removing too much rather than too little, and I made the SSN regex intentionally permissive for the same reason: it also catches ITIN-format numbers that start with 9, which a strict validity check would silently ignore even though those are real, sensitive tax IDs.

**Hash the input, never store it.** The audit log needs to prove a scrub happened and support compliance review, but if it stored the raw text it would just be a second place for the same data to leak from. Every record keeps a SHA-256 hash of the input, the cleaned output, and metadata: entity types, counts, risk score, timestamp. That's enough to prove the event occurred and reconstruct what kind of data was involved, without ever holding the sensitive data itself.

**Back-to-front redaction.** Replacing text with variable-length placeholders shifts every offset that comes after the replacement. Editing from the highest character offset down avoids that entirely: earlier positions are never touched by a later edit, so there's no off-by-N accumulation to debug.

**Storage that scales down and up.** SQLite by default so anyone can clone the repo and run it with zero setup. One environment variable swaps it for Postgres. I didn't want local development to require a database server just to try the thing out.

## Measuring it honestly

I built a 31-sentence labeled test set by hand, covering all eight entity types plus a handful of sentences with no PII at all, specifically to catch false positives, not just missed detections. Then I wrote a script that hits a running instance, compares every detected span against ground truth, and reports precision, recall, F1, and latency.

The first run against the live deployment came back at 78% F1. Reading through the false positives and false negatives it printed found two real bugs, not measurement noise: the credit card regex was occasionally capturing one trailing space past the actual number, and spaCy's person and organization spans sometimes included a trailing period or possessive "'s" that didn't belong to the entity. Both were two-line fixes. After patching them and re-running against the same live URL: 86% F1, 100% recall, 75% precision, 139ms mean latency.

That's the actual value of building the benchmark before writing the resume bullet. A benchmark that only ever produces a nice number isn't testing anything. This one caught real bugs on the first run, which is the whole point of measuring instead of guessing.

What's left in that 75% precision number is one specific, nameable pattern: spaCy's DATE label fires on relative-time words ("tomorrow," "yesterday," "Friday") that were never meant to be treated as sensitive, and its ORG label occasionally catches short all-caps terms like "SSN" or "API" that happen to look organization-shaped. I know exactly what's causing the remaining false positives, which is a different and better position to be in than not knowing.

## What I'd do with more time

Reversible tokenization behind an encrypted vault, so a support agent who is actually authorized to see a customer's real email could look it up, instead of every redaction being permanent. Per-tenant redaction policies, since not every company wants the same entity types redacted the same way. A tighter DATE detector, since that's the entire remaining false-positive story. Rate limiting and real authentication before this touches anything beyond a demo.

## Why this is the right scope

This isn't research. It's infrastructure that every team shipping an AI feature needs and that almost nobody builds until after the first incident. The value here isn't a novel detection technique, it's the judgment behind where to spend complexity: regex where regex is enough, a real NLP model where regex structurally cannot work, an LLM only as an opt-in extra, and a logging design that treats the log itself as a potential liability instead of an afterthought.
