#!/usr/bin/env python3
"""Validate Issue 37 corrected acceptance evidence without network access."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/migration"))
from artifacts import load_artifact

SHA256 = re.compile(r"^[0-9a-f]{64}$")
EDGES = {"first", "middle", "last"}
STATUSES = {"fresh-validated", "repaired", "failed-current-layout", "current-layout-unverified"}
EXCEPTIONS = {"DMagazineExtractor", "MSNExtractor", "PeopleExtractor", "ReutersExtractor", "SpektrumDeExtractor", "LadBibleExtractor", "NBCNewsExtractor"}


def fail(message):
    raise ValueError("cohort 37 evidence: " + message)


def require(condition, message):
    if not condition:
        fail(message)


def digest(value, label):
    require(isinstance(value, str) and SHA256.fullmatch(value), label + ": invalid SHA-256")


def artifact(record, label):
    require(isinstance(record, dict), label + ": missing artifact")
    path = record.get("path")
    digest(record.get("sha256"), label + ".sha256")
    require(isinstance(path, str), label + ": missing artifact path")
    return load_artifact(ROOT, path, record["sha256"])


def all_format_proof(identifier, correction, require_article_headline=True, require_semantic_paragraphs=True):
    proof = correction["independent_oracle"]
    capture = proof["capture"]
    require(capture.get("http_status") == 200 and isinstance(capture.get("final_url"), str), identifier + ": no successful article capture")
    try:
        datetime.fromisoformat(capture["captured_at"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError):
        fail(identifier + ": capture timestamp is invalid")
    digest(capture.get("raw_sha256"), identifier + ".raw")
    encoding = capture.get("encoding", {})
    require(encoding.get("strict_decode") is True, identifier + ": capture was not strictly decoded")
    digest(encoding.get("decoded_utf8_sha256"), identifier + ".decoded")

    source = proof["source"]
    digest(source.get("headline_sha256"), identifier + ".source_headline")
    permitted_origins = {"article h1", "semantic-main h1", "meta[property=og:title] (AOL canonical article title)"}
    if require_article_headline:
        require(source.get("headline_origin") in permitted_origins or
                (identifier == "TimesofindiaExtractor" and source.get("headline_origin") == "document h1"),
                identifier + ": headline is not independently article-scoped")
    else:
        require(source.get("headline_origin") in permitted_origins | {"document h1"},
                identifier + ": headline oracle is absent")
    body = source.get("body", {})
    body_kinds = {"semantic-paragraphs", "semantic-br-chunks"} if require_semantic_paragraphs else {"semantic-paragraphs", "semantic-visible-text", "semantic-br-chunks"}
    require(body.get("kind") in body_kinds, identifier + ": source body is not meaningful")
    digest(body.get("normalized_sha256"), identifier + ".source_body")
    require(body.get("normalized_length", 0) > 20, identifier + ": source body is not meaningful")
    edges = body.get("named_edges", {})
    require(set(edges) == EDGES, identifier + ": named source edges differ")
    for name, edge in edges.items():
        digest(edge.get("sha256"), identifier + "." + name + ".source")
        require(edge.get("length", 0) > 0, identifier + "." + name + ": empty source edge")

    formats = proof["parser"].get("formats", {})
    require(set(formats) == {"html", "markdown", "text"}, identifier + ": missing rendered format")
    require(not proof["parser"].get("errors"), identifier + ": probe reported a format error")
    outcomes = []
    for output_format, result in formats.items():
        digest(result.get("headline_sha256"), identifier + "." + output_format + ".headline")
        require(result.get("headline_matches_source") is (result["headline_sha256"] == source["headline_sha256"]),
                identifier + "." + output_format + ": headline flag conflicts with hashes")
        digest(result.get("rendered_visible_text_sha256"), identifier + "." + output_format + ".visible")
        require(result.get("rendered_visible_text_length", 0) > 0, identifier + "." + output_format + ": empty visible text")
        observed = result.get("named_body_edges", {})
        require(set(observed) == EDGES, identifier + "." + output_format + ": named result edges differ")
        for name, edge in observed.items():
            digest(edge.get("source_sha256"), identifier + "." + output_format + "." + name)
            require(edge["source_sha256"] == edges[name]["sha256"],
                    identifier + "." + output_format + "." + name + ": edge digest is not source-bound")
            require(type(edge.get("contained_anywhere")) is bool,
                    identifier + "." + output_format + "." + name + ": missing exact containment result")
        outcomes.append(result["headline_matches_source"] and all(edge["contained_anywhere"] for edge in observed.values()))
    return proof, all(outcomes)


def metadata_proof(identifier, correction, require_match):
    metadata = correction.get("metadata_presence", {})
    source = metadata.get("source", {})
    rendered = metadata.get("rendered_html", {})
    matches = metadata.get("matches", {})
    for field in ("author", "date_published", "lead_image"):
        require(type(source.get(field)) is bool, identifier + ": source " + field + " presence is missing")
        require(type(rendered.get(field)) is bool, identifier + ": rendered " + field + " presence is missing")
        require(matches.get(field) is (source[field] == rendered[field]),
                identifier + ": " + field + " match flag conflicts with source/result metadata")
        if require_match:
            require(matches[field], identifier + ": " + field + " metadata does not match")


def require_rps_repair(site, correction):
    proof, complete = all_format_proof(site["id"], correction)
    require(complete, "RPS repair has unresolved body or headline evidence")
    clutter = proof["source"].get("clutter", [])
    require(any(item.get("source_marker_present") is True for item in clutter), "RPS lacks actual source clutter")
    for output in proof["parser"]["formats"].values():
        observed = {item["selector"]: item for item in output.get("clutter", [])}
        for source_item in clutter:
            if source_item.get("source_marker_present"):
                require(observed.get(source_item["selector"], {}).get("absent_after_parse") is True,
                        "RPS clutter remains after parse: " + source_item["selector"])
    paired = correction.get("paired_no_fallback_proof", {})
    document = artifact(paired.get("artifact"), "RPS paired proof")
    require(paired.get("result") == document, "RPS paired proof does not bind its artifact")
    require(document.get("generic_fallback") is False, "RPS paired proof enabled generic fallback")
    for output_format in ("html", "markdown", "text"):
        legacy = document["results"]["legacy"]["formats"][output_format]
        current = document["results"]["current"]["formats"][output_format]
        require(legacy["lead_image_url"] == "", "RPS legacy selector unexpectedly succeeded")
        require(current["lead_image_url"] and not current["content_empty"],
                "RPS current selector lacks no-fallback red/green proof")


def require_content_repair(site, correction):
    _, complete = all_format_proof(site["id"], correction)
    require(complete, site["id"] + ": repaired selector lacks all-format body proof")
    proof = correction.get("content_no_fallback_proof", {})
    document = artifact(proof.get("artifact"), site["id"] + " no-fallback proof")
    result = document.get("results", {}).get(site["id"])
    require(result == proof.get("result"), site["id"] + ": repair proof does not bind artifact")
    require(document.get("generic_fallback") is False, site["id"] + ": repair proof enabled generic fallback")
    require(result["legacy"]["content_empty"] is True and result["current"]["content_empty"] is False,
            site["id"] + ": repair is not red/green")


def final_format_proof(identifier, proof):
    source = proof.get("source", {})
    segments = source.get("segments")
    require(isinstance(segments, list) and bool(segments), identifier + ": missing independent body segments")
    require(isinstance(source.get("root"), str) and bool(source["root"]), identifier + ": missing source article boundary")
    for index, segment in enumerate(segments):
        digest(segment.get("sha256"), f"{identifier}.source.segment[{index}]")
        require(segment.get("length", 0) > 0, identifier + ": empty source segment")
    for field in ("title", "author"):
        digest(source.get(field, {}).get("sha256"), identifier + ".source." + field)
    require(source["title"].get("length", 0) > 0, identifier + ": empty source headline")
    formats = proof.get("formats", {})
    require(set(formats) == {"html", "markdown", "text"}, identifier + ": incomplete format set")
    for output_format, result in formats.items():
        label = identifier + "." + output_format
        checks = result.get("checks", {})
        for field in ("definition_bound", "title", "author", "date_published", "lead_image_url", "cover"):
            require(checks.get(field) is True, label + ": failed " + field)
        retained = checks.get("body_segments")
        require(isinstance(retained, list) and len(retained) == len(segments) and
                all(value is True for value in retained), label + ": incomplete body retention")
        clutter = checks.get("clutter_absent")
        require(isinstance(clutter, list) and all(value is True for value in clutter), label + ": unresolved clutter")
        require(result.get("matched_segments") == len(segments) and result.get("segment_count") == len(segments),
                label + ": body counts are inconsistent")
        digest(result.get("content_sha256"), label + ".content")
        digest(result.get("visible_text", {}).get("sha256"), label + ".visible")


def validate_final_acceptance(site, record):
    identifier = site["id"]
    final = record["final_acceptance"]
    document = artifact({"path": final.get("artifact"), "sha256": final.get("artifact_sha256")}, identifier + " final proof")
    require(document.get("passed") is True, identifier + ": final artifact did not pass")
    proof = document.get("sites", {}).get(identifier)
    require(isinstance(proof, dict), identifier + ": site is absent from final proof")
    require(final.get("status") == record["status"] and final.get("all_checks_passed") is True,
            identifier + ": final disposition differs")
    require(proof.get("definition") == site["definition"], identifier + ": wrong definition in proof")
    actual_definition = hashlib.sha256((ROOT / site["definition"]).read_bytes()).hexdigest()
    require(proof.get("definition_sha256") == actual_definition == final.get("definition_sha256"),
            identifier + ": definition changed after the proof")
    require(proof.get("source") == final.get("source"), identifier + ": source oracle differs from artifact")
    require(document.get("probe_sha256") == final.get("probe_sha256"), identifier + ": probe digest differs")
    digest(final.get("probe_sha256"), identifier + ".probe")
    for output_format, result in proof["formats"].items():
        copied = {key: value for key, value in result.items() if key != "command"}
        require(final["formats"].get(output_format) == copied, identifier + ": format evidence differs from artifact")
    final_format_proof(identifier, proof)
    if record["status"] == "repaired":
        paired = final.get("paired_no_fallback", {})
        paired_document = artifact({"path": paired.get("artifact"), "sha256": paired.get("sha256")},
                                   identifier + " paired proof")
        result = paired_document.get("results", {}).get(identifier)
        require(isinstance(result, dict), identifier + ": paired site is absent")
        require(result.get("current_sha256") == actual_definition, identifier + ": paired definition is stale")
        require(paired.get("result") == result.get("result"), identifier + ": paired results differ")
        evaluation = result["result"]
        require(evaluation.get("fallback") is False and evaluation["legacy"]["content_empty"] is True and
                evaluation["current"]["content_empty"] is False, identifier + ": paired repair is not custom-only red/green")
        require(all(value is True for value in evaluation["current"]["contains"]) and
                all(value is True for value in evaluation["current"]["excludes"]), identifier + ": paired boundary failed")


def validate(cohort):
    spec = json.loads((ROOT / "evidence/cohorts/37-spec.json").read_text())
    expected_definitions = set(spec["definitions"])
    sites = cohort.get("sites")
    require(isinstance(sites, list) and len(sites) == 23, "must have exactly 23 cohort records")
    require({site.get("definition") for site in sites} == expected_definitions, "aggregate membership differs from immutable spec")
    require(len({site.get("id") for site in sites}) == 23, "aggregate IDs are not unique")

    counts = Counter()
    failed = []
    gaps = []
    for site in sites:
        identifier = site["id"]
        status = site.get("status")
        require(status in STATUSES, identifier + ": invalid status")
        evidence = site.get("evidence")
        require(evidence == f"evidence/sites/{identifier}.json", identifier + ": evidence path differs")
        record = json.loads((ROOT / evidence).read_text())
        require(record.get("id") == identifier and record.get("status") == status, identifier + ": site record disagrees")
        counts[status] += 1
        if status == "current-layout-unverified":
            require(identifier in EXCEPTIONS, identifier + ": unsupported current-layout exception")
            require(bool(record.get("status_reason")), identifier + ": missing access/rendering rationale")
            gaps.append({"id": identifier, "evidence": evidence})
            continue
        require(status != "failed-current-layout", identifier + ": unresolved failure blocks final acceptance")
        if "final_acceptance" in record:
            validate_final_acceptance(site, record)
            continue
        correction = record.get("correction_2026_09_19")
        require(isinstance(correction, dict), identifier + ": missing correction evidence")
        report = artifact(correction.get("capture_artifact"), identifier + " capture")
        require(correction.get("independent_oracle") == report["records"].get(identifier),
                identifier + ": evidence does not bind capture artifact")
        probe = correction.get("probe", {})
        digest(probe.get("sha256"), identifier + ".probe")
        require(probe["sha256"] == report.get("probe_sha256"), identifier + ": probe identity differs from artifact")
        proof, complete = all_format_proof(
            identifier, correction, require_article_headline=status != "failed-current-layout",
            require_semantic_paragraphs=status != "failed-current-layout",
        )
        metadata_proof(identifier, correction, require_match=status == "fresh-validated")
        if status == "fresh-validated":
            require(complete, identifier + ": fresh claim has unresolved comparison")
        elif status == "repaired":
            if identifier == "WwwRockpapershotgunComExtractor":
                require_rps_repair(site, correction)
            else:
                require_content_repair(site, correction)
        else:
            require(identifier not in EXCEPTIONS, identifier + ": obtained parser failure mislabeled unavailable")
            aggregate_gap = any(
                result.get("source_body_exactly_contained") is False
                for result in proof["parser"]["formats"].values()
            )
            require(not complete or proof["source"]["headline_origin"] == "document h1" or aggregate_gap,
                    identifier + ": failed disposition lacks an actual comparison gap")
            failed.append({"id": identifier, "evidence": evidence})

    expected_counts = {
        "total": 23,
        "fresh_validated": counts["fresh-validated"],
        "repaired": counts["repaired"],
        "failed_current_layout": counts["failed-current-layout"],
        "current_layout_unverified": counts["current-layout-unverified"],
    }
    require(cohort.get("counts") == expected_counts, "aggregate counts are not derived")
    require(cohort.get("current_layout_gaps") == gaps, "current-layout gaps are not derived")
    require(cohort.get("failed_current_layout") == failed, "failed-current-layout list is not derived")
    require(counts == Counter({"current-layout-unverified": 7, "fresh-validated": 6, "repaired": 10}),
            "final dispositions are unexpected")
    bundle = cohort.get("bundle", {})
    report = artifact({"path": bundle.get("report"), "sha256": bundle.get("report_sha256")}, "canonical conformance")
    require(report.get("passed") is True and report.get("http_operations") == 0,
            "canonical conformance did not pass offline")
    require(len(report["cases"]) == bundle.get("case_format_runs") and
            all(not case["failures"] for case in report["cases"]), "canonical case results differ")
    require(report["manifest_sha256"] == bundle.get("manifest_sha256") and
            report["archive_sha256"] == bundle.get("archive_sha256"), "canonical bundle identity differs")
    return expected_counts


def main():
    try:
        document = json.loads((ROOT / "evidence/cohorts/37.json").read_text())
        require("presenceonly" not in json.dumps(document).lower(), "presence-only evidence is forbidden")
        counts = validate(document)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps({"cohort": "selector-string-1", **counts}, sort_keys=True))


if __name__ == "__main__":
    main()
