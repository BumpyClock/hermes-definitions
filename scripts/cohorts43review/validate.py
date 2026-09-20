"""Check linked cohort-43 evidence without fetching pages or changing records."""

import argparse
import datetime
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHA256 = re.compile(r"[0-9a-f]{64}")
EDGES = {"first", "middle", "last"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value, label):
    require(isinstance(value, str) and SHA256.fullmatch(value), f"{label}: invalid SHA-256")


def rationale(value, label):
    require(isinstance(value, str) and value.strip(), f"{label}: missing rationale")


def text_comparison(value, label, mandatory=False):
    require(isinstance(value, dict), f"{label}: expected object")
    require(type(value.get("source_present")) is bool, f"{label}: missing source presence")
    if not value["source_present"]:
        require(not mandatory, f"{label}: independent source text is required")
        rationale(value.get("status"), label)
        return
    digest(value.get("source_sha256"), label + ".source")
    digest(value.get("result_sha256"), label + ".result")
    match = value["source_sha256"] == value["result_sha256"]
    require(value.get("normalized_match") is match, f"{label}: inconsistent match flag")
    if not match:
        rationale(value.get("normalization_reason"), label)
        require(value.get("reviewed_equivalence") is True, f"{label}: unmatched text lacks reviewed equivalence")


def date_comparison(value, label):
    require(isinstance(value, dict), f"{label}: expected object")
    require(type(value.get("source_present")) is bool, f"{label}: missing source presence")
    if not value["source_present"]:
        rationale(value.get("status"), label)
        return
    expected = value.get("expectedISO")
    actual = value.get("resultISO")
    require(isinstance(expected, str) and isinstance(actual, str), f"{label}: missing date values")
    source = datetime.datetime.fromisoformat(expected.replace("Z", "+00:00"))
    result = datetime.datetime.fromisoformat(actual.replace("Z", "+00:00"))
    match = source.date() == result.date() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", expected) else source == result
    require(match and value.get("match") is True, f"{label}: publication date mismatch")
    if expected != actual:
        rationale(value.get("normalization_reason"), label)


def validate(document):
    require(isinstance(document, dict), "expected evidence object")
    records = document["fresh_capture_records"]
    proofs = document["fresh_metadata_proofs"]
    require(isinstance(records, dict) and isinstance(proofs, dict), "capture and proof collections must be objects")
    require(set(records) == set(proofs), "capture and metadata-proof identities differ")
    require(len(records) == 9, "expected nine evaluated captures")
    for site, record in records.items():
        require(isinstance(record, dict), f"{site}: expected capture object")
        require(record.get("status") == 200, f"{site}: capture did not succeed")
        for key in ("original_raw_sha256", "decoded_input_sha256", "probe_sha256", "headline_sha256"):
            digest(record.get(key), site + "." + key)
        rationale(record.get("declared_encoding"), site + ".encoding")
        require(record.get("clutter_absent") is True, f"{site}: unresolved clutter")
        proof = proofs[site]
        require(isinstance(proof, dict), f"{site}: expected metadata-proof object")
        text_comparison(proof["headline"], site + ".headline", mandatory=True)
        require(proof["headline"]["source_sha256"] == record["headline_sha256"], f"{site}: headline evidence is not linked")
        text_comparison(proof["author"], site + ".author")
        date_comparison(proof["date"], site + ".date")
        digest(proof.get("rendered_body_sha256"), site + ".rendered_body")
        edges = record.get("body_edges")
        require(isinstance(edges, dict) and set(edges) == EDGES, f"{site}: edges must be named first/middle/last")
        for name, edge in edges.items():
            label = site + "." + name
            require(isinstance(edge, dict), label + ": expected edge object")
            digest(edge.get("source_sha256"), label)
            require(type(edge.get("retained")) is bool, label + ": missing retention result")
            if not edge["retained"]:
                exception = edge.get("exception", {})
                require(isinstance(exception, dict), label + ": expected exception object")
                require(exception.get("classification") == "intentional-non-article-removal", label + ": unexplained article loss")
                rationale(exception.get("selector"), label + ".selector")
                rationale(exception.get("reason"), label)
    return {"evaluated": len(records), "metadata_proofs": len(proofs), "named_edges": len(records) * 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence/cohorts/43.json")
    args = parser.parse_args()
    try:
        data = args.evidence.read_bytes()
        result = validate(json.loads(data))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"cohort 43 evidence: {error}\n")
    result["evidence_sha256"] = hashlib.sha256(data).hexdigest()
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
