"""Fail if retained final evidence no longer binds the current canonical corpus."""

import argparse
import json
from pathlib import Path

from qualify import ROOT, require
from bundle import archive_bytes, collect, source_identity
from protocol import digest, encode, file_records


def verify(root=ROOT):
    directory = root / "evidence/qualification/final"
    load = lambda name: json.loads((directory / name).read_text())
    manifest, pins, report, engine = map(load, (
        "manifest.json", "pins.json", "conformance-report.json", "engine.json"))
    spec, files, inputs = collect(root, root / "evidence/qualification/full-spec.json")
    require(manifest["source"] == source_identity(root, manifest["source"]["revision"], inputs),
            "final source identity differs from the selected corpus")
    require(manifest["source"]["state"] == "pristine", "final candidate is not pristine")
    require(manifest["files"] == file_records(files), "final payload files differ")
    require(manifest["engine"]["operations"] == spec["operations"] and
            manifest["engine"]["algorithms"] == spec["algorithms"], "final capabilities differ")
    require(digest((directory / "manifest.json").read_bytes()) ==
            pins["manifest_sha256"] == report["manifest_sha256"], "final manifest pin differs")
    require(digest(archive_bytes(files)) == pins["archive_sha256"] ==
            manifest["archive"]["sha256"] == report["archive_sha256"], "final archive pin differs")
    require(manifest["archive"]["name"] == pins["archive"], "final archive name differs")
    require(engine == pins["engine"] == report["engine"], "final engine identities differ")
    require(report["passed"] is True and report["errors"] == [] and
            report["http_operations"] == 0 and report["production_eligible"] is False and
            manifest["scope"] == report["scope"] == "pilot", "final conformance boundary differs")
    cases = json.loads(files["conformance.json"])["cases"]
    expected = [{"id": case["id"], "definition": case["definition"], "fixture": case["fixture"],
                 "format": output_format, "failures": []}
                for case in cases for output_format in case["formats"]]
    require(report["cases"] == expected, "final case/format coverage or result differs")
    host_rows = load("hosts.json")
    matrix = json.loads((root / "evidence/qualification/matrix.json").read_text())
    require({row["id"]: row["legacy_hosts"] for row in host_rows} ==
            {row["id"]: row["legacy_hosts"] for row in matrix["sites"]},
            "final host audit omits frozen host identities")
    require(sum(row["checks"] for row in host_rows) == 810, "final host check count differs")
    review = load("historical-review.json")
    require(digest((directory / "historical-comparison.json").read_bytes()) == review["comparison_sha256"],
            "historical comparison changed after review")
    require(digest((directory / "historical-observations.json").read_bytes()) == review["observations_sha256"],
            "historical observations changed after review")
    comparison = load("historical-comparison.json")
    require(comparison["candidate_engine"] == engine["source_revision"] and
            len(comparison["changed_observations"]) == review["changed_observations"] == 18 and
            comparison["comparison_exit_code"] == 1, "historical comparison identity differs")
    if "previous_engine_revision" in review:
        previous_path = root / "evidence/qualification/history/bc6d186/historical-observations.json"
        require(digest(previous_path.read_bytes()) == review["previous_observations_sha256"],
                "previous historical observations changed")
        previous = json.loads(previous_path.read_bytes())
        current = load("historical-observations.json")
        require(previous["engine_revision"] == review["previous_engine_revision"] and
                current["engine_revision"] == review["engine_revision"] == engine["source_revision"] and
                review["all_observation_rows_equal_previous"] is True and
                current["definition_identity"] == previous["definition_identity"] and
                current["observations"] == previous["observations"],
                "optimized engine changed historical observation rows")
    return {"definitions": len(spec["definitions"]), "case_format_runs": len(expected),
            "host_checks": 810, "historical_observations": 36, "production_eligible": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        print(json.dumps(verify(), sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"final evidence: {error}\n")


if __name__ == "__main__":
    main()
