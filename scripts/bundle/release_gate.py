"""Verify pinned full-inventory and cohort approval inputs; never manufacture approval."""

import argparse
import json
from pathlib import Path

from protocol import HEX, MAX_JSON, decode, digest, encode, fields, file_records, pairs, regular_file

BASELINE = "2cc319bac8ce6d869f64b4268a74ce293cfe336b"


def inventory(root):
    root = Path(root)
    files = {"source.json": regular_file(root / "source.json", MAX_JSON)}
    source = decode(files["source.json"])
    ids = source["active_ids"]
    if (source["engine_revision"] != BASELINE or type(source["active_count"]) is not int or
            source["active_count"] != 125 or type(ids) is not list or
            len(ids) != 125 or len(set(ids)) != 125):
        raise ValueError("expected the frozen 125-site inventory at the reviewed baseline pin")
    entries = sorted((root / "sites").iterdir())
    if {entry.name for entry in entries} != {name + ".json" for name in ids}:
        raise ValueError("inventory sites differ from exact frozen membership")
    members = {}
    for entry in entries:
        data = regular_file(entry, MAX_JSON)
        site = json.loads(data, object_pairs_hook=pairs)
        if (site["id"] + ".json" != entry.name or site["id"] not in ids or
                site["engine_revision"] != BASELINE or type(site["cohort"]) is not str or not site["cohort"]):
            raise ValueError(f"invalid inventory member: {entry.name}")
        files["sites/" + entry.name] = data
        members[site["id"]] = site["cohort"]
    return digest(encode(file_records(files))), members


def verify(root, inventory_pin, evidence_path, evidence_pin):
    actual, members = inventory(root)
    if actual != inventory_pin:
        raise ValueError("frozen inventory digest mismatch")
    data = regular_file(evidence_path, MAX_JSON)
    if not HEX.fullmatch(evidence_pin) or digest(data) != evidence_pin:
        raise ValueError("approved cohort evidence digest mismatch")
    evidence = decode(data)
    fields(evidence, ("protocol", "approved", "review", "inventory_sha256", "payload_sha256", "sites"))
    if (type(evidence["protocol"]) is not int or evidence["protocol"] != 1 or evidence["approved"] is not True or
            type(evidence["review"]) is not str or not evidence["review"].strip() or
            evidence["inventory_sha256"] != inventory_pin or not HEX.fullmatch(evidence["payload_sha256"]) or
            type(evidence["sites"]) is not list or len(evidence["sites"]) != 125):
        raise ValueError("full cohort approval and exact pinned payload are required")
    seen, definitions, previous = set(), set(), ""
    for site in evidence["sites"]:
        fields(site, ("id", "cohort", "definition", "cases"))
        if (site["id"] not in members or site["id"] in seen or site["id"] <= previous or
                site["cohort"] != members[site["id"]] or site["definition"] in definitions or
                type(site["cases"]) is not list or not site["cases"] or
                site["cases"] != sorted(set(site["cases"]))):
            raise ValueError(f"invalid full-cohort membership: {site['id']}")
        seen.add(site["id"])
        definitions.add(site["definition"])
        previous = site["id"]
    if seen != set(members):
        raise ValueError("incomplete migration inventory")
    return {"approved": True, "inventory_sha256": inventory_pin, "evidence_sha256": evidence_pin,
            "payload_sha256": evidence["payload_sha256"], "members": members, "sites": evidence["sites"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--evidence-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        gate = verify(args.inventory, args.inventory_sha256, args.evidence, args.evidence_sha256)
        with args.output.open("xb") as output:
            output.write(encode(gate))
        print(json.dumps({"release_gate_sha256": digest(encode(gate))}))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"release gate: {error}\n")


if __name__ == "__main__":
    main()
