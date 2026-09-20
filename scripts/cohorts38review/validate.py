#!/usr/bin/env python3
"""Reject structurally inconsistent Issue 38 cohort-B evidence."""

import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
COHORT = ROOT / "evidence/cohorts/38.json"
ALLOWED = {"fresh-capture-only", "repaired", "current-layout-unverified"}


def fail(message):
    print(f"cohort 38 evidence: {message}", file=sys.stderr)
    raise SystemExit(1)


def source_title(expected):
    metadata = expected.get("metadata", {})
    title = metadata.get("title", {}) if isinstance(metadata, dict) else {}
    headline = expected.get("headline", {})
    if not isinstance(headline, dict):
        headline = {}
    return title.get("source") or headline.get("source_document_title")


def meaningful_paragraph_match(expected, actual):
    normalized = expected.get("normalized_body")
    actual_normalized = actual.get("normalized_body")
    if isinstance(normalized, dict) and isinstance(actual_normalized, dict):
        return (normalized.get("present") is True and actual_normalized.get("present") is True and
                normalized.get("sha256") == actual_normalized.get("sha256") and
                normalized.get("length") == actual_normalized.get("length"))
    source = expected.get("paragraphs", {})
    parser = actual.get("body_paragraphs", actual.get("paragraphs", {}))
    if not isinstance(source, dict) or not isinstance(parser, dict) or source.get("count", 0) < 1:
        return False
    names = ("first", "middle", "last")
    source_hashes = set()
    for name in names:
        fingerprint = source.get(name, {})
        if not isinstance(fingerprint, dict) or fingerprint.get("present") is not True:
            return False
        source_hashes.add(fingerprint.get("sha256"))
    parser_hashes = {
        parser.get(name, {}).get("sha256")
        for name in names
        if isinstance(parser.get(name), dict) and parser[name].get("present") is True
    }
    if source_hashes & parser_hashes:
        return True
    for field in ("parser_matches", "parser_contains"):
        values = source.get(field, {})
        if isinstance(values, dict) and any(values.get(name) is True for name in names):
            return True
        values = parser.get(field, {})
        if isinstance(values, dict) and any(values.get(name) is True for name in names):
            return True
    return False


def main():
    cohort = json.loads(COHORT.read_text())
    sites = cohort.get("sites")
    if not isinstance(sites, list) or len(sites) != 23:
        fail("must contain exactly 23 frozen sites")
    ids = [site.get("id") for site in sites]
    if len(set(ids)) != len(ids) or any(not isinstance(site_id, str) for site_id in ids):
        fail("site IDs must be unique strings")

    counts = Counter()
    retention_gaps = []
    for site_id in ids:
        record_path = ROOT / "evidence/sites" / f"{site_id}.json"
        if not record_path.is_file():
            fail(f"missing record for {site_id}")
        record = json.loads(record_path.read_text())
        aggregate_record = next(site for site in sites if site["id"] == site_id)
        if aggregate_record != record:
            fail(f"{site_id} aggregate evidence does not match its site record")
        status = record.get("status")
        if status not in ALLOWED:
            fail(f"{site_id} has invalid status {status!r}")
        if record.get("id") != site_id or record.get("cohort") != cohort.get("cohort"):
            fail(f"{site_id} does not identify the frozen cohort")
        attempts = record.get("freshattempts")
        if not isinstance(attempts, list) or not attempts:
            fail(f"{site_id} has no bounded public attempt")
        outcome = record.get("actualoutcome")
        if not isinstance(outcome, dict) or not isinstance(outcome.get("review"), str):
            fail(f"{site_id} lacks an outcome review")
        parser = outcome.get("parser_evaluation")
        if not isinstance(parser, dict) or not isinstance(parser.get("formats"), dict):
            fail(f"{site_id} lacks ParseHTML format evidence")
        if status == "fresh-capture-only":
            attempt = attempts[-1]
            if attempt.get("http_status") != 200 or not attempt.get("final_url"):
                fail(f"{site_id} fresh evidence lacks a successful final response")
            review = outcome["review"].lower()
            if any(word in review for word in ("404", "listing", "category page", "not a representative article")):
                fail(f"{site_id} incorrectly labels a non-article response fresh")
            if parser.get("substantive_body_observed") is not True:
                fail(f"{site_id} fresh evidence lacks a substantive parser body")
            comparison = record.get("source_vs_parser", {})
            expected = comparison.get("expected_source", {}) if isinstance(comparison, dict) else {}
            actual = comparison.get("actual_parser", {}).get("html", {}) if isinstance(comparison, dict) else {}
            if not source_title(expected):
                fail(f"{site_id} fresh evidence lacks an independent source headline")
            if not meaningful_paragraph_match(expected, actual):
                fail(f"{site_id} fresh evidence lacks meaningful source paragraph retention")
        elif status == "repaired":
            proof = outcome.get("repair_proof")
            if not isinstance(proof, dict) or proof.get("old_selector_failed") is not True or proof.get("new_selector_passed") is not True:
                fail(f"{site_id} repaired status lacks before/after proof")
            fixture = proof.get("fixture")
            if (not isinstance(fixture, str) or not (ROOT / fixture).is_file() or
                    proof.get("fixture_old_selector_matches") != 0 or
                    not isinstance(proof.get("fixture_new_selector_matches"), int) or
                    proof["fixture_new_selector_matches"] < 1):
                fail(f"{site_id} repaired status lacks a selector red/green fixture")
            if proof.get("live_current_content_bytes", 0) <= proof.get("live_legacy_content_bytes", 0):
                fail(f"{site_id} repaired status lacks a live parser improvement")
        counts[status] += 1
        retention = outcome.get("paragraph_retention", {})
        flags = retention.get("first_middle_last", {}) if isinstance(retention, dict) else {}
        if (retention.get("not_applicable") is not True and
                all(isinstance(flags.get(name), bool) for name in ("first", "middle", "last")) and
                not all(flags.values())):
            retention_gaps.append({
                "id": site_id,
                "first_middle_last": flags,
                "source_paragraph_count": retention.get("source_paragraph_count"),
            })

    expected = {
        "fresh_capture_only": counts["fresh-capture-only"],
        "repaired": counts["repaired"],
        "current_layout_unverified": counts["current-layout-unverified"],
    }
    if cohort.get("counts") != {**expected, "accounted": len(ids)}:
        fail("aggregate counts must be derived from per-site statuses")
    if cohort.get("gap_log", {}).get("paragraph_retention") != retention_gaps:
        fail("aggregate paragraph-retention gaps must be derived from all site records")


if __name__ == "__main__":
    main()
