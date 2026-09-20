"""Reject contradictory active assertions in cohort-40 acceptance records."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ACCEPTED = {"fresh-validated", "repaired"}
RETAINED_FLAGS = {"present_in_output", "retained_in_rendered_output", "contained_anywhere"}


def check_assertions(value, path):
    if isinstance(value, list):
        for index, entry in enumerate(value):
            check_assertions(entry, f"{path}[{index}]")
    elif isinstance(value, dict):
        status = value.get("evidence_status", "")
        if isinstance(status, str) and status.startswith(("historical", "superseded")):
            return
        for key in RETAINED_FLAGS:
            if value.get(key) is False:
                raise ValueError(f"{path}.{key}: active retention failure")
        if value.get("expected_absent") is True and value.get("output_present") is not False:
            raise ValueError(f"{path}: expected clutter absence was not established")
        for key, entry in value.items():
            if key not in {"historical_probes", "historical", "superseded"}:
                check_assertions(entry, f"{path}.{key}")


def validate(record):
    identifier = record.get("registry_id", record.get("id", "<unknown>"))
    fresh = record["fresh"]
    status = record.get("status")
    if status is None:
        status = fresh.get("status")
    if not isinstance(status, str):
        raise ValueError(f"{identifier}: missing acceptance status")
    if status not in ACCEPTED:
        return {"site": identifier, "status": status, "accepted": False}
    pointer = fresh.get("authoritative_evidence")
    if not isinstance(pointer, str) or not pointer:
        raise ValueError(f"{identifier}: missing authoritative evidence pointer")
    evidence = record
    for key in pointer.split("."):
        if not isinstance(evidence, dict) or key not in evidence:
            raise ValueError(f"{identifier}: invalid evidence pointer {pointer}")
        evidence = evidence[key]
    if not isinstance(evidence, dict) or not evidence:
        raise ValueError(f"{identifier}: empty authoritative evidence")
    check_assertions(fresh, identifier + ".fresh")
    check_assertions(evidence, identifier + "." + pointer)
    return {"site": identifier, "status": status, "accepted": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", action="append", help="registry identifier; repeat for a reviewed subset")
    args = parser.parse_args()
    try:
        identifiers = args.site or json.loads((ROOT / "evidence/cohorts/40.json").read_text())["members"]
        results = [validate(json.loads((ROOT / "evidence/sites" / (identifier + ".json")).read_text()))
                   for identifier in identifiers]
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"cohort 40 evidence: {error}\n")
    print(json.dumps({
        "scope": "assertion-consistency-only",
        "sites": results,
        "consistent_fresh_claims": sum(r["accepted"] for r in results),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
