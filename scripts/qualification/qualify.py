"""Reconcile the frozen inventory, canonical corpus, and recorded cohort outcomes."""

import argparse
from collections import Counter
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/bundle"))
from bundle import collect
from protocol import digest, encode, file_records
from release_gate import inventory

COHORTS = (37, 38, 39, 40, 43, 44, 45)
FORMATS = ["html", "markdown", "text"]
STATUSES = {"fresh-validated", "fresh-capture-only", "repaired", "current-layout-unverified"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(root, name):
    return json.loads((root / name).read_text())


def module(name):
    spec = importlib.util.spec_from_file_location(
        f"qualification_cohort_{name}", ROOT / f"scripts/cohorts{name}review/validate.py")
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def accepted_formats(formats, field, label):
    require(set(formats) == set(FORMATS), f"{label}: missing output format")
    for name, output in formats.items():
        values = output[field]
        require(isinstance(values, list) and values and all(item is True for item in values),
                f"{label}/{name}: unresolved source retention")


def validate_dom(record):
    if record["status"] == "current-layout-unverified":
        require(bool(record["actualoutcome"]["review"]), "missing DOM exception rationale")
        return
    require(record["status"] == "fresh-validated", "unexpected DOM outcome")
    captures = record["freshattempts"]
    require(captures and captures[-1]["http_status"] == 200, "missing successful DOM capture")
    proof = record["actualoutcome"].get("semantic_body_proof")
    if proof:
        accepted_formats({name: {"matches": values} for name, values in
                          proof["rendered_format_matches"].items()}, "matches", record["id"])
    else:
        accepted_formats(captures[-1]["yaml_parser"]["formats"],
                         "paragraph_sha256_match", record["id"])


def active_gates(root):
    for number in (37, 38, 39, 40, 43):
        subprocess.run([sys.executable, str(root / f"scripts/cohorts{number}review/validate.py")],
                       check=True, capture_output=True)
    v37 = module(37)
    for identifier in read(root, "evidence/cohorts/40.json")["members"]:
        record = read(root, f"evidence/sites/{identifier}.json")
        if "final_acceptance" in record:
            # Cohort 40 also repairs media/clutter while legacy prose is nonempty.
            checked = copy.deepcopy(record)
            checked["status"] = checked["final_acceptance"]["status"] = "fresh-validated"
            v37.validate_final_acceptance(
                {"id": identifier, "definition": record["definition"]}, checked)
            if record["status"] == "repaired":
                paired = record["final_acceptance"]["paired_no_fallback"]
                document = v37.artifact({"path": paired["artifact"], "sha256": paired["sha256"]}, identifier)
                proof = document["results"][identifier]
                require(proof["current_sha256"] == digest((root / record["definition"]).read_bytes()),
                        f"{identifier}: stale paired definition")
                result = proof["result"]
                require(result == paired["result"] and result["fallback"] is False,
                        f"{identifier}: unbound repair or generic fallback")
                legacy, current = result["legacy"], result["current"]
                require(legacy["content_empty"] or
                        any(value is False for value in legacy["contains"] + legacy["excludes"]),
                        f"{identifier}: missing red repair evidence")
                require(not current["content_empty"] and current["contains"] and
                        all(value is True for value in current["contains"] + current["excludes"]),
                        f"{identifier}: repair did not pass")
        pointer = record["fresh"].get("authoritative_evidence")
        if not pointer:
            continue
        proof = record
        for part in pointer.split("."):
            proof = proof[part]
        if "definition_sha256" in proof:
            require(proof["definition_sha256"] == digest((root / record["definition"]).read_bytes()),
                    f"{identifier}: stale authoritative definition")
        if pointer == "fresh.current_proof":
            document = v37.artifact({"path": proof["artifact"], "sha256": proof["artifact_sha256"]}, identifier)
            require(all(proof[key] == document[identifier][key] for key in ("source", "formats")),
                    f"{identifier}: authoritative results differ from retained artifact")
            for name in FORMATS:
                output = proof["formats"][name]
                exact = (output["strict_equal"] is True and
                         output["normalized_sha256"] == proof["source"]["normalized_sha256"])
                equivalence = proof.get("reviewed_format_equivalence", {})
                equivalent = (name == "markdown" and
                              equivalence.get("reviewed_commonmark_equivalence") is True and
                              equivalence.get("source_character_order_preserved") is True and
                              equivalence.get("nonwhitespace_difference") is False and
                              equivalence.get("source_sha256") == proof["source"]["normalized_sha256"] and
                              equivalence.get("rendered_markdown_sha256") == output["normalized_sha256"] and
                              len(equivalence.get("inserted_ascii_spaces", [])) ==
                              output["normalized_chars"] - proof["source"]["normalized_chars"])
                require(exact or equivalent,
                        f"{identifier}/{name}: source body differs")
        if "captured_article_reconciliation" in proof:
            comparison = proof["captured_article_reconciliation"]
            require(set(comparison["formats"]) == set(FORMATS), f"{identifier}: missing formats")
            for name, output in comparison["formats"].items():
                require(output["source_paragraphs_total"] > 0 and
                        output["source_paragraphs_matched"] == output["source_paragraphs_total"],
                        f"{identifier}/{name}: paragraph loss")
                require(output["source_headings_matched"] == output["source_headings_total"],
                        f"{identifier}/{name}: heading loss")
    for identifier in read(root, "evidence/cohorts/44.json")["members"]:
        validate_dom(read(root, f"evidence/sites/{identifier}.json"))
    for identifier in read(root, "evidence/cohorts/45.json")["members"]:
        record = read(root, f"evidence/sites/{identifier}.json")
        if record["status"] == "fresh-repaired":
            accepted_formats({name: {"matches": values} for name, values in
                              record["actualoutcome"]["source_edge_retention"].items()},
                             "matches", identifier)
        elif record["status"] == "fresh-validated":
            outputs = record["yaml_parser"]["formats"]
            require(not record["yaml_parser"]["errors"], f"{identifier}: parser errors")
            checks = {name: {"matches": output.get("semantic_rendered_paragraph_sha256_match",
                                                  output.get("paragraph_sha256_match"))}
                      for name, output in outputs.items()}
            accepted_formats(checks, "matches", identifier)
        elif record["status"] == "current-layout-unverified":
            require(bool(record.get("actualoutcome", {}).get("review") or record["fresh"].get("reason")),
                    f"{identifier}: missing exception rationale")


def reconcile(root):
    inventory_pin, members = inventory(root / "inventory")
    cohort_ids, definitions, sources, operations, algorithms = {}, [], [], set(), set()
    for number in COHORTS:
        cohort = read(root, f"evidence/cohorts/{number}.json")
        identifiers = cohort.get("members", [site["id"] for site in cohort.get("sites", [])])
        require(len(identifiers) == len(set(identifiers)), f"cohort {number}: duplicate members")
        for identifier in identifiers:
            require(identifier not in cohort_ids and identifier in members,
                    f"cohort {number}: repeated or unknown member {identifier}")
            require(members[identifier] == cohort["cohort"], f"{identifier}: cohort differs from inventory")
            cohort_ids[identifier] = number
        spec = read(root, f"evidence/cohorts/{number}-spec.json")
        definitions.extend(spec["definitions"])
        sources.extend(spec["case_sources"])
        operations.update(spec["operations"])
        algorithms.update(spec["algorithms"])
    require(set(cohort_ids) == set(members), "cohorts omit frozen inventory members")
    require(len(definitions) == len(set(definitions)) == 125, "duplicate or missing cohort definitions")
    canonical = {str(path.relative_to(root)) for path in (root / "definitions").iterdir()}
    require(set(definitions) == canonical, "unreconciled canonical additions or omissions")
    require({path.name for path in (root / "evidence/sites").iterdir()} ==
            {identifier + ".json" for identifier in members}, "unreconciled evidence additions or omissions")
    require(all(source.get("formats") == FORMATS for source in sources), "all three formats are required")
    spec = {"protocol": 1, "definitions": sorted(definitions),
            "case_sources": sorted(sources, key=lambda source: (source["definition"], source["path"])),
            "operations": sorted(operations), "algorithms": sorted(algorithms)}
    sites = []
    for identifier in sorted(members):
        record = read(root, f"evidence/sites/{identifier}.json")
        number = cohort_ids[identifier]
        require(record.get("id", record.get("registry_id")) == identifier, f"{identifier}: evidence identity mismatch")
        require(record["cohort"] == members[identifier], f"{identifier}: evidence cohort mismatch")
        definition = record["definition"]
        require(definition in definitions, f"{identifier}: unknown definition")
        status = record.get("status", record.get("fresh", {}).get("status"))
        evidence = f"evidence/sites/{identifier}.json"
        if number == 43:
            cohort = read(root, "evidence/cohorts/43.json")
            status = "fresh-validated" if identifier in cohort["fresh_capture_records"] else "current-layout-unverified"
            require("fresh_record" in record if status == "fresh-validated" else "fresh_exception" in record,
                    f"{identifier}: missing linked evidence")
        if number == 39:
            aggregate = next(site for site in read(root, "evidence/cohorts/39.json")["sites"]
                             if site["id"] == identifier)
            status = aggregate["status"]
        if status == "fresh-repaired":
            status = "repaired"
        require(status in STATUSES, f"{identifier}: unresolved acceptance status {status!r}")
        frozen = read(root, f"inventory/sites/{identifier}.json")
        hostnames = sorted(set([frozen["configuration"]["Domain"]] +
                               (frozen["configuration"]["SupportedDomains"] or [])))
        sites.append({"id": identifier, "cohort": members[identifier], "issue": number,
                      "definition": definition, "definition_sha256": digest((root / definition).read_bytes()),
                      "status": status, "evidence": evidence, "legacy_hosts": hostnames})
    require(len({site["definition"] for site in sites}) == 125, "site definitions are not one-to-one")
    evidence_files = {str(path.relative_to(root)): path.read_bytes()
                      for path in sorted((root / "evidence").rglob("*.json"))
                      if "qualification" not in path.relative_to(root / "evidence").parts}
    matrix = {"protocol": 1, "inventory_sha256": inventory_pin,
              "evidence_sha256": digest(encode(file_records(evidence_files))),
              "production_approved": False, "counts": dict(sorted(Counter(site["status"] for site in sites).items())),
              "sites": sites}
    return spec, matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="explicitly regenerate the derived spec and matrix")
    args = parser.parse_args()
    try:
        active_gates(ROOT)
        spec, matrix = reconcile(ROOT)
        directory = ROOT / "evidence/qualification"
        for name, value in (("full-spec.json", spec), ("matrix.json", matrix)):
            path = directory / name
            if args.write:
                directory.mkdir(exist_ok=True)
                path.write_bytes(encode(value))
            else:
                require(path.read_bytes() == encode(value), f"{name}: derived evidence is stale")
        _, payload, _ = collect(ROOT, directory / "full-spec.json")
        cases = json.loads(payload["conformance.json"])["cases"]
        print(json.dumps({"definitions": len(spec["definitions"]), "cases": len(cases),
                          "case_format_runs": sum(len(case["formats"]) for case in cases),
                          "counts": matrix["counts"], "inventory_sha256": matrix["inventory_sha256"],
                          "payload_sha256": digest(encode(file_records(payload))),
                          "production_approved": False}, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"qualification: {error}\n")


if __name__ == "__main__":
    main()
