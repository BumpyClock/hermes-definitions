"""Prepare and check independent candidate bundles using a caller-selected real engine."""

import argparse
import io
import json
import subprocess
import tarfile
from pathlib import Path

from protocol import (CONTRACT, HEX, IDENTIFIER, MAX_ENTRIES, MAX_FILE, MAX_JSON,
                      MAX_PAYLOAD, REVISION, decode, digest, encode, fields,
                      file_records, local_input, payload_paths, pinned_revision, regular_file,
                      run, safe_name)


def names(value, allow_empty=False):
    if (type(value) is not list or (not allow_empty and not value) or len(value) > 128 or
            any(type(item) is not str or not IDENTIFIER.fullmatch(item) for item in value) or
            value != sorted(set(value))):
        raise ValueError("capabilities must be explicit sorted unique name arrays")


def formats(value):
    if (type(value) is not list or not value or
            any(type(item) is not str or item not in ("html", "markdown", "text") for item in value) or
            value != sorted(set(value))):
        raise ValueError("formats must be sorted unique html/markdown/text arrays")
    return value


def assertions(value):
    if (type(value) is not list or len(value) > 128 or
            any(type(item) is not str or not item or len(item.encode()) > 8192 for item in value)):
        raise ValueError("assertions must be arrays of nonempty bounded strings")
    return value


def archive_bytes(files):
    payload_paths(files)
    if not files or len(files) > MAX_ENTRIES or sum(map(len, files.values())) > MAX_PAYLOAD:
        raise ValueError("archive payload bounds exceeded")
    output = io.BytesIO()
    for name, data in sorted(files.items()):
        safe_name(name)
        if not data or len(data) > MAX_FILE:
            raise ValueError(f"empty or oversized payload: {name}")
        header = tarfile.TarInfo(name)
        header.size, header.mode, header.mtime = len(data), 0o644, 0
        header.uid = header.gid = 0
        header.uname = header.gname = ""
        output.write(header.tobuf(format=tarfile.USTAR_FORMAT, encoding="ascii"))
        output.write(data)
        output.write(b"\0" * ((-len(data)) % 512))
    output.write(b"\0" * 1024)
    return output.getvalue()


def selected_engine(executable, receipt):
    expected = decode(regular_file(receipt, MAX_JSON))
    fields(expected, ("protocol", "build_id", "source_revision", "source_sha256", "boundary",
                      "executable_sha256", "schema", "operations", "algorithms"))
    if (type(expected["protocol"]) is not int or expected["protocol"] != 1 or
            type(expected["schema"]) is not int or expected["schema"] != 1 or
            expected["boundary"] != "fixture-resolver-v1"):
        raise ValueError("unsupported candidate receipt protocol/schema/boundary")
    for key in ("build_id", "source_sha256", "executable_sha256"):
        if type(expected[key]) is not str or not HEX.fullmatch(expected[key]):
            raise ValueError(f"invalid candidate {key}")
    if type(expected["source_revision"]) is not str or not REVISION.fullmatch(expected["source_revision"]):
        raise ValueError("invalid candidate source revision")
    names(expected["operations"])
    names(expected["algorithms"], allow_empty=True)
    executable = Path(executable).absolute()
    if digest(regular_file(executable, 512 << 20)) != expected["executable_sha256"]:
        raise ValueError("selected engine executable digest mismatch")
    actual = decode(run([str(executable), "-describe"]))
    if actual != expected:
        raise ValueError("selected engine build/receipt identity mismatch")
    return executable, expected


def conformance(executable, receipt, manifest_path, manifest_pin, archive_path, archive_pin, work,
                gate=None, gate_pin=None):
    executable, engine = selected_engine(executable, receipt)
    if not HEX.fullmatch(manifest_pin) or not HEX.fullmatch(archive_pin):
        raise ValueError("explicit manifest and archive SHA-256 pins required")
    command = [str(executable), "-manifest", str(Path(manifest_path).absolute()),
               "-manifest-sha256", manifest_pin, "-archive", str(Path(archive_path).absolute()),
               "-archive-sha256", archive_pin, "-engine-sha256", engine["executable_sha256"],
               "-engine-build-id", engine["build_id"], "-work", str(Path(work).absolute())]
    if gate:
        if not gate_pin or not HEX.fullmatch(gate_pin):
            raise ValueError("release gate requires an explicit digest")
        command += ["-release-gate", str(Path(gate).absolute()), "-release-gate-sha256", gate_pin]
    elif gate_pin:
        raise ValueError("gate pin without gate")
    result = subprocess.run(command, capture_output=True, timeout=300, check=False)
    report = decode(result.stdout)
    if (report.get("engine") != engine or report.get("manifest_sha256") != manifest_pin or
            report.get("archive_sha256") != archive_pin or
            type(report.get("passed")) is not bool or
            (result.returncode == 0) != report["passed"]):
        raise ValueError("candidate returned a mismatched conformance report")
    return report


def collect(root, spec_path):
    spec_data = regular_file(spec_path, MAX_JSON)
    spec = decode(spec_data)
    fields(spec, ("protocol", "definitions", "case_sources", "operations", "algorithms"))
    if type(spec["protocol"]) is not int or spec["protocol"] != 1:
        raise ValueError("invalid spec protocol")
    names(spec["operations"])
    names(spec["algorithms"], allow_empty=True)
    if (type(spec["definitions"]) is not list or not spec["definitions"] or
            len(spec["definitions"]) > 1024 or type(spec["case_sources"]) is not list or not spec["case_sources"]):
        raise ValueError("explicit bounded definition and case-source lists required")
    try:
        spec_name = str(Path(spec_path).absolute().relative_to(Path(root).absolute()))
    except ValueError:
        spec_name = "external-spec.json"
    inputs = {spec_name: spec_data}
    files, cases, seen = {}, [], set()
    for name in spec["definitions"]:
        safe_name(name)
        if len(name.split("/")) != 2 or not name.startswith("definitions/") or not name.endswith(".yaml") or name in files:
            raise ValueError(f"duplicate or unsupported definition path: {name}")
        files[name] = inputs[name] = local_input(root, name)
    for source in spec["case_sources"]:
        fields(source, ("definition", "path", "prefix"), ("formats", "contains_formats"))
        selected_formats = formats(source.get("formats", ["html"]))
        contains_formats = formats(source["contains_formats"]) if "contains_formats" in source else []
        if any(format not in selected_formats for format in contains_formats):
            raise ValueError("contains_formats must be a subset of selected formats")
        if source["definition"] not in files or not IDENTIFIER.fullmatch(source["prefix"]):
            raise ValueError("case source references missing definition or invalid prefix")
        path = safe_name(source["path"])
        data = local_input(root, path)
        inputs[path] = data
        doc = decode(data)
        fields(doc, ("synthetic", "source_commit", "source_file", "cases"))
        if (type(doc["synthetic"]) is not bool or not REVISION.fullmatch(doc["source_commit"]) or
                type(doc["source_file"]) is not str or not doc["source_file"] or
                type(doc["cases"]) is not list or not doc["cases"]):
            raise ValueError(f"invalid case-source provenance: {path}")
        for case in doc["cases"]:
            fields(case, ("file", "seed", "url", "exactly_once", "exclude"),
                   ("title", "author", "date_published", "lead_image_url", "content", "domain", "contains"))
            filename = safe_name(case["file"])
            if "/" in filename or not filename.endswith(".html"):
                raise ValueError(f"invalid fixture filename: {filename}")
            fixture = safe_name(str(Path(path).parent / filename))
            if len(fixture.split("/")) != 3 or not fixture.startswith("fixtures/"):
                raise ValueError("fixtures must live at fixtures/<site>/<name>.html")
            case_id = source["prefix"] + "-" + filename.removesuffix(".html")
            if not IDENTIFIER.fullmatch(case_id) or case_id in seen:
                raise ValueError(f"duplicate or invalid case ID: {case_id}")
            seen.add(case_id)
            files[fixture] = inputs[fixture] = local_input(root, fixture)
            row = {"id": case_id, "definition": source["definition"], "fixture": fixture,
                          "url": case["url"], "synthetic": doc["synthetic"],
                          "expect": {key: case[key] for key in ("title", "author", "date_published",
                                     "lead_image_url", "content", "domain") if key in case},
                          "exactly_once": assertions(case["exactly_once"]), "exclude": assertions(case["exclude"])}
            if "formats" in source:
                row["formats"] = selected_formats
            if "contains" in case:
                if not contains_formats or not case["contains"]:
                    raise ValueError("contains assertions require explicit nonempty contains_formats")
                row["contains"] = {format: assertions(case["contains"]) for format in contains_formats}
            count = len(row["exactly_once"]) + len(row["exclude"]) + sum(len(items) for items in row.get("contains", {}).values())
            if count > 128:
                raise ValueError(f"case {case_id}: assertion count exceeds 128")
            for format in selected_formats:
                if not row["expect"] and not row["exactly_once"] and not row.get("contains", {}).get(format):
                    raise ValueError(f"case {case_id}: {format} requires a positive assertion")
            cases.append(row)
    files["conformance.json"] = encode({"protocol": 1, "cases": sorted(cases, key=lambda case: case["id"])})
    return spec, files, inputs


def source_identity(root, revision, inputs):
    state = "pristine"
    for name, data in inputs.items():
        original = subprocess.run(["git", "-C", str(root), "show", revision + ":" + name],
                                  capture_output=True, check=False)
        if original.returncode or original.stdout != data:
            state = "overlay"
    return {"repository": "https://github.com/BumpyClock/hermes-definitions",
            "revision": revision, "state": state, "inputs_sha256": digest(encode(file_records(inputs)))}


def prepare(root, revision, spec_path, version, scope, output, engine, receipt, gate=None, gate_pin=None):
    pinned_revision(root, revision)
    if not IDENTIFIER.fullmatch(version) or scope not in ("pilot", "complete"):
        raise ValueError("invalid definitions version or scope")
    selected_engine(engine, receipt)
    spec, files, inputs = collect(root, spec_path)
    if scope == "complete":
        if not gate or not gate_pin or not HEX.fullmatch(gate_pin):
            raise ValueError("complete production candidates require separately approved pinned inventory/cohort evidence")
        gate_data = regular_file(gate, MAX_JSON)
        if digest(gate_data) != gate_pin:
            raise ValueError("release gate digest mismatch")
        approved = decode(gate_data)
        fields(approved, ("approved", "inventory_sha256", "evidence_sha256", "payload_sha256", "members", "sites"))
        if approved["approved"] is not True or len(approved["members"]) != 125:
            raise ValueError("complete candidates require all 125 approved inventory members")
        if digest(encode(file_records(files))) != approved["payload_sha256"]:
            raise ValueError("payload differs from approved cohort evidence")
        files["coverage.json"] = encode({"protocol": 1, "inventory_sha256": approved["inventory_sha256"],
                                         "evidence_sha256": approved["evidence_sha256"],
                                         "payload_sha256": approved["payload_sha256"], "sites": approved["sites"]})
        inputs["approved-gate.json"] = gate_data
    elif gate or gate_pin:
        raise ValueError("pilot bundles cannot request production certification")
    archive = archive_bytes(files)
    archive_pin = digest(archive)
    archive_name = f"definitions-{version}-{archive_pin}.tar"
    manifest = {"protocol": 1, "version": version, "scope": scope,
                "source": source_identity(root, revision, inputs), "definition_schema": 1,
                "engine": {"contract": CONTRACT, "operations": spec["operations"], "algorithms": spec["algorithms"]},
                "archive": {"name": archive_name, "format": "ustar-v1", "sha256": archive_pin, "size": len(archive)},
                "files": file_records(files)}
    manifest_data = encode(manifest)
    if len(manifest_data) > MAX_JSON:
        raise ValueError("manifest size exceeds protocol bound")
    output = Path(output).absolute()
    output.mkdir(exist_ok=False)
    manifest_path, archive_path = output / "manifest.json", output / archive_name
    manifest_path.write_bytes(manifest_data)
    archive_path.write_bytes(archive)
    report = conformance(engine, receipt, manifest_path, digest(manifest_data), archive_path, archive_pin,
                         output / "loaded-definitions", gate, gate_pin)
    (output / "conformance-report.json").write_bytes(encode(report))
    (output / "pins.json").write_bytes(encode({"manifest_sha256": digest(manifest_data), "archive_sha256": archive_pin,
                                               "archive": archive_name, "engine": report["engine"]}))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("prepare")
    pack.add_argument("--repository", type=Path, required=True)
    pack.add_argument("--revision", required=True)
    pack.add_argument("--spec", type=Path, required=True)
    pack.add_argument("--version", required=True)
    pack.add_argument("--scope", choices=("pilot", "complete"), required=True)
    pack.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("check")
    check.add_argument("--manifest", type=Path, required=True)
    check.add_argument("--manifest-sha256", required=True)
    check.add_argument("--archive", type=Path, required=True)
    check.add_argument("--archive-sha256", required=True)
    check.add_argument("--work", type=Path, required=True)
    for command in (pack, check):
        command.add_argument("--engine", type=Path, required=True, help="trusted local executable, never a bundle field")
        command.add_argument("--engine-receipt", type=Path, required=True, help="trusted receipt for the selected executable")
        command.add_argument("--release-gate", type=Path)
        command.add_argument("--release-gate-sha256")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            report = prepare(args.repository, args.revision, args.spec, args.version, args.scope, args.output,
                             args.engine, args.engine_receipt, args.release_gate, args.release_gate_sha256)
        else:
            report = conformance(args.engine, args.engine_receipt, args.manifest, args.manifest_sha256,
                                 args.archive, args.archive_sha256, args.work, args.release_gate, args.release_gate_sha256)
        print(json.dumps(report, sort_keys=True))
        if not report["passed"]:
            parser.exit(1, "candidate conformance failed; inspect the recorded case/engine/bundle identities\n")
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"candidate bundle: {error}\n")


if __name__ == "__main__":
    main()
