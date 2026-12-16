"""Benchmark: precision, recall, F1, and latency against a running instance.

Usage:
    python benchmarks/run_benchmark.py                # tests localhost:8000
    python benchmarks/run_benchmark.py --url https://privacy-firewall-ai.onrender.com

Measures detection accuracy against a hand-labeled test set (30 sentences,
including deliberate negative cases) and wall-clock latency per request.
Prints a resume-ready summary line at the end.
"""
from __future__ import annotations

import argparse
import statistics
import time

import httpx

from labeled_test_set import LABELED_CASES


def score_one(predicted: set[tuple[str, str]], expected: set[tuple[str, str]]) -> tuple[int, int, int]:
    """Return (true_positives, false_positives, false_negatives) for one case."""
    tp = len(predicted & expected)
    fp = len(predicted - expected)
    fn = len(expected - predicted)
    return tp, fp, fn


def run(base_url: str) -> None:
    client = httpx.Client(timeout=90)

    # Free-tier deploys sleep after idle and take 30-60s to wake on the first
    # request. Send one throwaway request first so the real benchmark measures
    # steady-state latency, not a one-off cold start — and report the wake
    # time separately so it's visible, not hidden.
    print(f"Warming up {base_url} (handles free-tier cold start if asleep)...")
    warm_start = time.perf_counter()
    try:
        client.get(f"{base_url}/health")
    except Exception:
        pass
    warm_elapsed = (time.perf_counter() - warm_start) * 1000
    if warm_elapsed > 2000:
        print(f"  Cold start detected: {warm_elapsed:.0f} ms to wake the instance.\n")
    else:
        print(f"  Already warm ({warm_elapsed:.0f} ms).\n")

    total_tp = total_fp = total_fn = 0
    latencies_ms: list[float] = []
    failures: list[str] = []

    print(f"Running {len(LABELED_CASES)} labeled cases against {base_url}\n")

    for i, (text, expected) in enumerate(LABELED_CASES, start=1):
        start = time.perf_counter()
        try:
            resp = client.post(f"{base_url}/scrub", json={"text": text})
            resp.raise_for_status()
        except Exception as exc:
            failures.append(f"  Case {i}: request failed ({exc})")
            continue
        elapsed_ms = (time.perf_counter() - start) * 1000
        latencies_ms.append(elapsed_ms)

        data = resp.json()
        predicted = {(e["type"], e["text"]) for e in data["entities"]}

        tp, fp, fn = score_one(predicted, expected)
        total_tp += tp
        total_fp += fp
        total_fn += fn

        status = "OK" if (fp == 0 and fn == 0) else "MISS"
        print(f"  [{status}] case {i:2d} ({elapsed_ms:6.1f} ms)  tp={tp} fp={fp} fn={fn}  \"{text[:55]}...\"")
        if fp:
            print(f"           false positives: {predicted - expected}")
        if fn:
            print(f"           false negatives: {expected - predicted}")

    if failures:
        print("\nRequest failures:")
        print("\n".join(failures))

    precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else 1.0
    recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"  Cases run:        {len(LABELED_CASES) - len(failures)}/{len(LABELED_CASES)}")
    print(f"  True positives:   {total_tp}")
    print(f"  False positives:  {total_fp}")
    print(f"  False negatives:  {total_fn}")
    print(f"  Precision:        {precision:.1%}")
    print(f"  Recall:           {recall:.1%}")
    print(f"  F1 score:         {f1:.1%}")
    if latencies_ms:
        print(f"  Mean latency:     {statistics.mean(latencies_ms):.0f} ms")
        print(f"  P95 latency:      {sorted(latencies_ms)[int(len(latencies_ms) * 0.95)]:.0f} ms")
    print("=" * 60)

    if not latencies_ms:
        print("\nNo successful requests — check the API is running and reachable at that URL.")
        return

    print(f"\nResume-ready line:")
    print(
        f'  "Achieved {f1:.0%} F1 score ({precision:.0%} precision, {recall:.0%} recall) '
        f'across a labeled benchmark of {len(LABELED_CASES)} test cases spanning 8 PII types, '
        f'with a mean detection latency of {statistics.mean(latencies_ms):.0f}ms per request."'
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the running API")
    args = parser.parse_args()
    run(args.url.rstrip("/"))