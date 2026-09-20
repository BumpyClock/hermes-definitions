#!/usr/bin/env python3
"""Reject Issue 39 fresh-validation claims without independent retention proof."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/migration"))
from artifacts import load_artifact

COHORT = ROOT / "evidence/cohorts/39.json"
DISPUTED = {
    "AppleNewsroomExtractor", "BuzzapJpExtractor", "GeniusExtractor", "GothamistExtractor",
    "IciRadioCanadaCaExtractor", "JvndbJvnJpExtractor", "LittleThingsExtractor",
    "PastebinExtractor", "SBNationExtractor", "TechCrunchExtractor", "ThoughtCatalogExtractor",
    "WeeklyAsciiJpExtractor", "YomiuriCoJpExtractor",
}
REPAIRS = {
    "GeniusExtractor", "IciRadioCanadaCaExtractor", "LittleThingsExtractor",
    "SBNationExtractor", "ThoughtCatalogExtractor",
}


def fail(message):
    print(f"cohort 39 evidence: {message}", file=sys.stderr)
    raise SystemExit(1)


def require_fresh_proof(identifier, record):
    proof = record.get("independent_capture_2026_09_19")
    if not isinstance(proof, dict):
        fail(f"{identifier} lacks corrected independent capture")
    capture = proof.get("capture", {})
    source = proof.get("source", {})
    formats = proof.get("parser", {}).get("formats", {})
    if capture.get("http_status") != 200 or not isinstance(capture.get("final_url"), str):
        fail(f"{identifier} lacks a successful public article capture")
    if not all(isinstance(capture.get(key), str) and len(capture[key]) == 64
               for key in ("raw_sha256", "decoded_utf8_sha256")):
        fail(f"{identifier} lacks raw and decoded capture digests")
    if not isinstance(source.get("headline"), str) or not source["headline"].strip():
        fail(f"{identifier} lacks an independently observed source headline")
    if source.get("body_kind") == "paragraphs":
        hashes = source.get("paragraph_sha256")
        if not isinstance(hashes, list) or not hashes:
            fail(f"{identifier} has presence-only paragraph evidence")
    elif source.get("body_kind") == "normalized-body-text":
        if not isinstance(source.get("normalized_body_sha256"), str) or source.get("normalized_body_length", 0) < 20:
            fail(f"{identifier} lacks meaningful non-paragraph body evidence")
    else:
        fail(f"{identifier} has no site-appropriate source body evidence")

    for output_format in ("html", "markdown", "text"):
        parser = formats.get(output_format)
        if not isinstance(parser, dict) or parser.get("headline_matches_source") is not True:
            fail(f"{identifier} {output_format} headline does not match independent source")
    presence = formats["text"].get("source_parts_present_anywhere")
    if not isinstance(presence, list) or not presence or not any(item is True for item in presence):
        fail(f"{identifier} text output lacks source body retention")


def require_paired_result(identifier, result):
    if (result.get("definitions_configured") is not True or result.get("fallback") is not False or
            result.get("content_type") != "html"):
        fail(f"{identifier} paired proof did not disable generic fallback")
    legacy, current = result.get("legacy"), result.get("current")
    if not isinstance(legacy, dict) or not isinstance(current, dict):
        fail(f"{identifier} paired proof lacks legacy/current extraction results")
    if legacy.get("content_empty") is not True or legacy.get("content_length") != 0:
        fail(f"{identifier} legacy equivalent unexpectedly extracted content")
    contains, excludes = current.get("contains"), current.get("excludes")
    if (current.get("content_empty") is not False or current.get("content_length", 0) < 1 or
            not isinstance(contains, list) or not contains or not all(contains) or
            not isinstance(excludes, list) or not excludes or not all(excludes)):
        fail(f"{identifier} current custom rule lacks positive/noise-free extraction")


def require_repair_proof(identifier, record, status):
    if status != "repaired":
        fail(f"{identifier} custom-rule repair must be classified repaired")
    proof = record.get("paired_no_fallback_proof")
    if not isinstance(proof, dict):
        fail(f"{identifier} lacks executable paired repair proof")
    artifact = proof.get("artifact")
    artifact_sha256 = proof.get("artifact_sha256")
    if not isinstance(artifact, str) or not isinstance(artifact_sha256, str):
        fail(f"{identifier} lacks a pinned paired-proof artifact")
    try:
        results = load_artifact(ROOT, artifact, artifact_sha256).get("results", {})
    except (ValueError, OSError) as error:
        fail(f"{identifier}: {error}")
    result = results.get(identifier)
    if result != proof.get("result"):
        fail(f"{identifier} paired-proof result differs from its artifact")
    require_paired_result(identifier, result)


def validate(cohort):
    sites = cohort.get("sites")
    if not isinstance(sites, list) or len(sites) != 23:
        fail("must contain exactly 23 frozen sites")
    identifiers = [site.get("id") for site in sites]
    if set(DISPUTED) - set(identifiers):
        fail("missing disputed fresh-validation record")

    counts = Counter()
    for aggregate in sites:
        identifier = aggregate["id"]
        path = ROOT / "evidence/sites" / f"{identifier}.json"
        if not path.is_file():
            fail(f"missing record for {identifier}")
        record = json.loads(path.read_text())
        if aggregate.get("definition") != record.get("definition"):
            fail(f"{identifier} aggregate definition differs from site evidence")
        if aggregate.get("evidence") != f"evidence/sites/{identifier}.json":
            fail(f"{identifier} aggregate evidence path is inconsistent")
        status = aggregate.get("status")
        if status not in {"fresh-validated", "repaired", "current-layout-unverified"}:
            fail(f"{identifier} has invalid status {status!r}")
        if identifier in DISPUTED - REPAIRS and status != "fresh-validated":
            fail(f"{identifier} must retain an explicit corrected fresh-validation outcome")
        if identifier in DISPUTED:
            require_fresh_proof(identifier, record)
        if identifier in REPAIRS:
            require_repair_proof(identifier, record, status)
        counts[status] += 1

    expected = {
        "fresh-validated": counts["fresh-validated"],
        "repaired": counts["repaired"],
        "current-layout-unverified": counts["current-layout-unverified"],
    }
    if cohort.get("status_counts") != expected:
        fail("status_counts must be derived from site records")
    if sum(expected.values()) != len(sites):
        fail("status_counts do not account for the frozen cohort")
    expected_gaps = [
        {"id": site["id"], "evidence": site["evidence"]}
        for site in sites if site["status"] == "current-layout-unverified"
    ]
    if cohort.get("current_layout_gaps") != expected_gaps:
        fail("current_layout_gaps must be derived from current-layout-unverified sites")


def main():
    validate(json.loads(COHORT.read_text()))


if __name__ == "__main__":
    main()
