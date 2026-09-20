"""Compare public results and actual host matching using an immutable engine snapshot."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/bundle"))
from prepare_engine import SHIM, snapshot
from protocol import digest, encode, file_records, offline_environment, pinned_revision, run


def replace_once(data, before, after):
    if data.count(before) != 1:
        raise ValueError("selected engine no longer has the reviewed contract-snapshot seam")
    return data.replace(before, after)


def prepare(engine, revision, output):
    pinned_revision(engine, revision)
    files = snapshot(engine, revision)
    main = files["scripts/contract-snapshot/main.go"]
    main = replace_once(main, b'\thermes "github.com/BumpyClock/hermes"',
                        b'\t"github.com/BumpyClock/hermes/internal/definitionbundle/offline"\n'
                        b'\thermes "github.com/BumpyClock/hermes"')
    main = replace_once(main, b'func main() {\n', b'''func main() {
	offline.Configure([]string{"deadspin.com", "www.theguardian.com", "www.npr.org"})
	http.DefaultTransport = transport(func(*http.Request) (*http.Response, error) {
		return nil, fmt.Errorf("offline qualification: unexpected HTTP request")
	})
	definitionDirectory := flag.String("definitions", "", "explicit definition directory")
''')
    main = replace_once(main, b'\tflag.Parse()\n', b'''\tflag.Parse()
	definitions, err := hermes.LoadDefinitions(*definitionDirectory)
	if err != nil { panic(err) }
''')
    marker = b'client := hermes.New(hermes.WithContentType(format), hermes.WithTransport(response(string(body), "text/html; charset=utf-8", http.StatusOK)))'
    main = replace_once(main, marker, marker[:-1] + b', hermes.WithDefinitions(definitions))')
    files["scripts/contract-snapshot/main.go"] = main
    files["internal/validation/url.go"] = replace_once(
        files["internal/validation/url.go"], b"resolver := &net.Resolver{}",
        b"resolver := definitionConformanceResolver{}")
    files["internal/validation/definition_conformance_dns.go"] = SHIM
    files["scripts/qualification-hosts/main.go"] = (ROOT / "scripts/qualification/hosts.go").read_bytes()
    output.mkdir(exist_ok=False)
    source = output / "source"
    for name, data in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    env = offline_environment(output)
    for name, package in (("contract-snapshot", "./scripts/contract-snapshot"),
                          ("hosts", "./scripts/qualification-hosts")):
        run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags=-buildid=",
             "-o", str(output / name), package], cwd=source, env=env, timeout=600)
    provenance = {"engine_revision": revision, "source_sha256": digest(encode(file_records(files))),
                  "builder_sha256": digest(Path(__file__).read_bytes()),
                  "hosts_source_sha256": digest((ROOT / "scripts/qualification/hosts.go").read_bytes()),
                  "go_version": run(["go", "version"], cwd=source, env=env).decode().strip(),
                  "executables": {name: digest((output / name).read_bytes())
                                  for name in ("contract-snapshot", "hosts")},
                  "boundary": "fixture-resolver-v1"}
    (output / "provenance.json").write_bytes(encode(provenance))


def evaluate(engine, revision, output):
    prepare(engine, revision, output)
    host_report = run([str(output / "hosts"), str(ROOT), str(ROOT / "evidence/qualification/matrix.json")])
    (output / "hosts.json").write_bytes(host_report)
    rows, originals = [], {}
    for path in sorted((ROOT / "fixtures/baseline").glob("*/case.json")):
        case = json.loads(path.read_text())
        data = run([str(output / "contract-snapshot"), "-definitions", str(ROOT / "definitions"),
                    "-fixtures", str(path.parent), "-match", case["input"]])
        rows.extend(json.loads(line) for line in data.splitlines())
        originals.update({row["id"]: row for row in
                          map(json.loads, (path.parent / case["legacy"]).read_text().splitlines())})
    files = {path.name: path.read_bytes() for path in sorted((ROOT / "definitions").glob("*.yaml"))}
    observations = {"engine_revision": revision,
                    "definition_identity": {"kind": "snapshot", "sha256": digest(encode(file_records(files)))},
                    "observations": rows}
    candidate = output / "observations.json"
    candidate.write_bytes(encode(observations))
    comparison = subprocess.run([sys.executable, str(ROOT / "scripts/baseline/baseline.py"),
                                 "compare", "--candidate", str(candidate)],
                                capture_output=True, check=False)
    if not comparison.stdout:
        raise ValueError(comparison.stderr.decode())
    report = json.loads(comparison.stdout)
    report["comparison_exit_code"] = comparison.returncode
    report["field_differences"] = []
    for row in rows:
        original = originals[row["id"]]
        fields = {}
        for key in sorted(set(original) | set(row)):
            if row.get(key) != original.get(key):
                if key == "result":
                    fields[key] = {field: {"legacy": original[key].get(field), "candidate": row[key].get(field)}
                                   for field in sorted(set(original[key]) | set(row[key]))
                                   if original[key].get(field) != row[key].get(field)}
                else:
                    fields[key] = {"legacy": original.get(key), "candidate": row.get(key)}
        if fields:
            report["field_differences"].append({"id": row["id"], "fields": fields})
    (output / "comparison.json").write_bytes(encode(report))
    print(json.dumps({"observations": len(rows), "changed": len(report["changed_observations"]),
                      "assertion_review": report["assertion_review"], "hosts": len(json.loads(host_report)),
                      "comparison_exit_code": comparison.returncode}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        evaluate(args.engine.absolute(), args.revision, args.output.absolute())
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"historical comparison: {error}\n")


if __name__ == "__main__":
    main()
