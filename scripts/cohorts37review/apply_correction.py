#!/usr/bin/env python3
"""Apply the bounded Issue 37 correction reports to cohort-owned evidence."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT.parent / "hermes/bin/issue37-cohortA-correction"
PAIRED_ARTIFACT = ROOT.parent / "hermes/bin/issue37-cohortA-correction-paired-v4/paired-results.json"
FRESH = {"AOLExtractor", "AsahiComExtractor", "MashableComExtractor"}
REPAIRED = {"InquisitrExtractor", "PopSugarExtractor", "TimesofindiaExtractor", "WwwIpaGoJpExtractor", "WwwRockpapershotgunComExtractor"}
EXTERNAL_UNVERIFIED = {"LadBibleExtractor", "NBCNewsExtractor"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(path):
    return json.loads(path.read_text()), {
        "path": os.path.relpath(path, ROOT),
        "sha256": sha256(path),
    }


def gap_reason(identifier, proof):
    source = proof["source"]
    formats = proof["parser"]["formats"]
    if source["headline_origin"] == "document h1":
        return "The available document-level h1 is not an article-scoped independent headline oracle."
    if source["body"]["kind"] != "semantic-paragraphs":
        return "The source body lacks independently retained semantic paragraph boundaries."
    gaps = []
    for output_format, result in formats.items():
        if not result["headline_matches_source"]:
            gaps.append(output_format + " headline")
        gaps.extend(
            output_format + " " + name + " body edge"
            for name, edge in result["named_body_edges"].items()
            if not edge["contained_anywhere"]
        )
    if gaps:
        return "Current capture obtained, but strict source-oracle comparison fails: " + ", ".join(gaps) + "."
    return "Current capture obtained, but the normalized aggregate source-body proof is not exactly contained in every rendered output."


def correction_record(proof, artifact, probe_sha):
    return {
        "protocol": 1,
        "capture_artifact": artifact,
        "probe": {
            "binary": "../hermes/bin/full-transition-structured41-probe/migration-probe",
            "sha256": probe_sha,
        },
        "independent_oracle": proof,
    }


def main():
    main_report, main_artifact = report(ARTIFACT / "capture-report-v2.json")
    records = main_report["records"]
    core_report, core_artifact = report(ARTIFACT / "corefinal-markdown-diagnosis-v1.json")
    records["MashableComExtractor"] = core_report["records"]["MashableComExtractor"]
    inquisitr_report, inquisitr_artifact = report(ARTIFACT / "inquisitr-current-selector-v2.json")
    records["InquisitrExtractor"] = inquisitr_report["records"]["InquisitrExtractor"]
    ipa_report, ipa_artifact = report(ARTIFACT / "ipa-repair-v2.json")
    records["WwwIpaGoJpExtractor"] = ipa_report["records"]["WwwIpaGoJpExtractor"]
    popsugar_report, popsugar_artifact = report(ARTIFACT / "popsugar-current-article-v1.json")
    records["PopSugarExtractor"] = popsugar_report["records"]["PopSugarExtractor"]
    toi_report, toi_artifact = report(ARTIFACT / "toi-article-br-v1.json")
    records["TimesofindiaExtractor"] = toi_report["records"]["TimesofindiaExtractor"]
    asahi_report, asahi_artifact = report(ARTIFACT / "asahi-body-v3.json")
    records["AsahiComExtractor"] = asahi_report["records"]["AsahiComExtractor"]
    paired, paired_artifact = report(PAIRED_ARTIFACT)
    content_repairs, content_repairs_artifact = report(ROOT.parent / "hermes/bin/issue37-cohortA-content-repairs-v5/results.json")
    cohort_path = ROOT / "evidence/cohorts/37.json"
    cohort = json.loads(cohort_path.read_text())
    for aggregate in cohort["sites"]:
        identifier = aggregate["id"]
        path = ROOT / "evidence/sites" / f"{identifier}.json"
        site = json.loads(path.read_text())
        aggregate["evidence"] = str(path.relative_to(ROOT))
        if identifier not in records:
            continue
        proof = records[identifier]
        artifact = core_artifact if identifier == "MashableComExtractor" else asahi_artifact if identifier == "AsahiComExtractor" else inquisitr_artifact if identifier == "InquisitrExtractor" else ipa_artifact if identifier == "WwwIpaGoJpExtractor" else popsugar_artifact if identifier == "PopSugarExtractor" else toi_artifact if identifier == "TimesofindiaExtractor" else main_artifact
        site["superseded_2026_09_19"] = {
            "reason": "The earlier positional paragraph/hash claim is not acceptance evidence after the corrected independent-oracle review.",
            "correction": "correction_2026_09_19",
        }
        probe_sha = core_report["probe_sha256"] if identifier == "MashableComExtractor" else asahi_report["probe_sha256"] if identifier == "AsahiComExtractor" else inquisitr_report["probe_sha256"] if identifier == "InquisitrExtractor" else ipa_report["probe_sha256"] if identifier == "WwwIpaGoJpExtractor" else popsugar_report["probe_sha256"] if identifier == "PopSugarExtractor" else toi_report["probe_sha256"] if identifier == "TimesofindiaExtractor" else main_report["probe_sha256"]
        site["correction_2026_09_19"] = correction_record(proof, artifact, probe_sha)
        prior = site.get("independent_source_parser", {})
        source_metadata = prior.get("source_expected", {})
        rendered_metadata = prior.get("parser_observed", {})
        presence_match = prior.get("source_vs_parser", {}).get("metadata_presence_match", {})
        site["correction_2026_09_19"]["metadata_presence"] = {
            "source": {
                "author": source_metadata.get("author_present"),
                "date_published": source_metadata.get("date_present"),
                "lead_image": source_metadata.get("lead_image_present"),
            },
            "rendered_html": {
                "author": rendered_metadata.get("author_present"),
                "date_published": rendered_metadata.get("date_present"),
                "lead_image": rendered_metadata.get("lead_image_present"),
            },
            "matches": {
                "author": presence_match.get("author"),
                "date_published": presence_match.get("date"),
                "lead_image": presence_match.get("lead_image"),
            },
        }
        if identifier in {"InquisitrExtractor", "PopSugarExtractor", "TimesofindiaExtractor", "WwwIpaGoJpExtractor"}:
            rendered = proof["parser"]["formats"]["html"]
            site["correction_2026_09_19"]["metadata_presence"]["rendered_html"] = {
                "author": rendered["author_present"],
                "date_published": rendered["date_published_present"],
                "lead_image": rendered["lead_image_present"],
            }
            site["correction_2026_09_19"]["metadata_presence"]["matches"] = {
                field: site["correction_2026_09_19"]["metadata_presence"]["source"][field] ==
                site["correction_2026_09_19"]["metadata_presence"]["rendered_html"][field]
                for field in ("author", "date_published", "lead_image")
            }
        if identifier in EXTERNAL_UNVERIFIED:
            status = "current-layout-unverified"
            reason = "The successful response is a rendering/access shell: its only semantic article paragraphs are summary, author, topic, or Piano-loading UI rather than an independently observable article body."
        elif identifier in FRESH:
            status = "fresh-validated"
            reason = "Representative capture has an independent canonical headline and all named source body edges are retained in HTML, Markdown, and text."
        elif identifier in REPAIRED:
            status = "repaired"
            reason = "Current-layout selector repair has all-format source proof and a generic-fallback-disabled red/green artifact."
            if identifier == "WwwRockpapershotgunComExtractor":
                site["correction_2026_09_19"]["paired_no_fallback_proof"] = {"artifact": paired_artifact, "result": paired}
            else:
                site["correction_2026_09_19"]["content_no_fallback_proof"] = {
                    "artifact": content_repairs_artifact,
                    "result": content_repairs["results"][identifier],
                }
        else:
            status = "failed-current-layout"
            reason = gap_reason(identifier, proof)
        site["status"] = status
        site["status_reason"] = reason
        path.write_text(json.dumps(site, indent=2) + "\n")
        aggregate["status"] = status

    counts = Counter(site["status"] for site in cohort["sites"])
    cohort["counts"] = {
        "total": len(cohort["sites"]),
        "fresh_validated": counts["fresh-validated"],
        "repaired": counts["repaired"],
        "failed_current_layout": counts["failed-current-layout"],
        "current_layout_unverified": counts["current-layout-unverified"],
    }
    cohort["current_layout_gaps"] = [
        {"id": site["id"], "evidence": site["evidence"]}
        for site in cohort["sites"] if site["status"] == "current-layout-unverified"
    ]
    cohort["failed_current_layout"] = [
        {"id": site["id"], "evidence": site["evidence"]}
        for site in cohort["sites"] if site["status"] == "failed-current-layout"
    ]
    cohort["tested_engine"] = {
        "contract": "hermes-local-definitions-v1",
        "build_id": "47360ef99a27254df7d24f9733e66dad76207717577716ec60e2c6dfbf35e4e4",
        "executable_sha256": "e3a3dabb1689f91ac0c7e13c96a6f2db6c8d3f8ba5473888efc06d5a64b095d7",
        "receipt": "../hermes/bin/full-transition-corefinal-candidate/engine.json",
    }
    cohort["bundle"] = {
        "version": "cohort37-corefinal",
        "scope": "pilot",
        "spec": "evidence/cohorts/37-spec.json",
        "manifest_sha256": "f734ecb2a75ff536648f1d7d81325ed91766f46d74cbdf42a777ad1c79a88ae1",
        "archive_sha256": "2b6e6fca5d1b2da2f914bed723f61740146c2fe3d5066d18e0baa934588e151d",
        "case_format_runs": 156,
        "http_operations": 0,
        "offline_lookups": 294,
    }
    cohort_path.write_text(json.dumps(cohort, indent=2) + "\n")


if __name__ == "__main__":
    main()
