"""Build an explicitly pinned engine plus an explicit, narrowly owned conformance overlay."""

import argparse
import io
import json
import tarfile
from pathlib import Path

from protocol import decode, digest, encode, file_records, offline_environment, pinned_revision, regular_file, run
import source_overlay

OWNED = ("cmd/definition-conformance", "internal/definitionbundle")
BOUNDARY = "fixture-resolver-v1"
EXCLUDED_LINKS = (".claude/skills", ".codex/skills")
SHIM = b'''package validation

import "github.com/BumpyClock/hermes/internal/definitionbundle/offline"

type definitionConformanceResolver = offline.Resolver

func init() { offline.Installed = true }
'''


def snapshot(repository, revision):
    archive = run(["git", "-C", str(repository), "archive", "--format=tar", revision])
    files = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as stream:
        for member in stream:
            name = member.name
            if member.isdir():
                continue
            if member.issym() and name in EXCLUDED_LINKS and member.linkname == "../.agents/skills":
                continue
            # Source paths need not follow the narrower payload filename profile.
            if not member.isfile() or name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"unsupported source entry: {name}")
            if member.size > 64 << 20:
                raise ValueError(f"oversized source entry: {name}")
            files[name] = stream.extractfile(member).read()
    return files


def prepare(repository, revision, output, overlay_root=None, source_root=None, source_manifests=None):
    if overlay_root is not None and (source_root is not None or source_manifests):
        raise ValueError("legacy conformance overlay and explicit source overlays cannot be combined")
    if (source_root is not None) != bool(source_manifests):
        raise ValueError("source root and pinned overlay manifests must be supplied together")
    pinned_revision(repository, revision)
    files = snapshot(repository, revision)
    overlay = {}
    overlays = []
    if overlay_root is not None:
        for owner in OWNED:
            root = Path(overlay_root) / owner
            if root.is_symlink() or not root.is_dir():
                raise ValueError(f"missing or linked explicit overlay: {root}")
            for entry in sorted(root.rglob("*")):
                if entry.is_symlink():
                    raise ValueError(f"linked overlay: {entry}")
                if entry.is_file():
                    name = str(entry.relative_to(overlay_root))
                    if "__pycache__" in entry.parts:
                        continue
                    overlay[name] = regular_file(entry)
        overlay = source_overlay.stable_files(overlay_root, sorted(overlay))
        # Replace only these owned trees; an omitted overlay file is an explicit deletion.
        files = {name: data for name, data in files.items()
                 if not any(name.startswith(owner + "/") for owner in OWNED)}
        files.update(overlay)
    if source_manifests:
        overlay, overlays = source_overlay.verify(source_root, revision, source_manifests)
        deletions = sorted(name for item in overlays for name in item["deletions"])
        for name in deletions:
            if name not in files:
                raise ValueError(f"selected deletion is absent from prepared pinned source: {name}")
            del files[name]
        files.update(overlay)
    else:
        deletions = []
    if "cmd/definition-conformance/main.go" not in files:
        raise ValueError("selected source has no candidate runner; supply the explicit conformance overlay")
    source_path = "internal/validation/url.go"
    before = files[source_path]
    marker = b"resolver := &net.Resolver{}"
    if before.count(marker) != 1:
        raise ValueError("selected engine lacks the reviewed DNS seam; refusing a different boundary")
    files[source_path] = before.replace(marker, b"resolver := definitionConformanceResolver{}")
    shim_path = "internal/validation/definition_conformance_dns.go"
    if shim_path in files:
        raise ValueError("unexpected pre-existing offline DNS shim")
    files[shim_path] = SHIM
    destinations = {}
    for name in sorted(files):
        folded = name.lower()
        if folded in destinations:
            raise ValueError(f"case-folded prepared-source collision: {destinations[folded]} and {name}")
        destinations[folded] = name
    source_sha256 = digest(encode(file_records(files)))
    output = Path(output).absolute()
    output.mkdir(parents=False, exist_ok=False)
    source = output / "source"
    source.mkdir()
    for name, data in sorted(files.items()):
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    env = offline_environment(output)
    version = run(["go", "version"], cwd=source, env=env).decode().strip()
    target = json.loads(run(["go", "env", "-json", "GOOS", "GOARCH", "CGO_ENABLED"], cwd=source, env=env))
    provenance = {
        "protocol": 1, "source_repository": "https://github.com/BumpyClock/hermes",
        "source_revision": revision, "source_sha256": source_sha256,
        "overlay_sha256": digest(encode(file_records(overlay))), "overlay_paths": sorted(overlay),
        "overlay_deletions": deletions, "source_overlays": overlays,
        "source_state": "overlay" if overlay or deletions else "pinned-with-test-boundary",
        "builder_files": file_records({name: regular_file(Path(__file__).parent / name)
                                      for name in ("prepare_engine.py", "source_overlay.py", "protocol.py")}),
        "excluded_source_links": list(EXCLUDED_LINKS),
        "boundary": BOUNDARY, "go_version": version, "target": target,
    }
    build_id = digest(encode(provenance))
    executable = output / "definition-conformance"
    run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags",
         f"-buildid= -X main.buildID={build_id} -X main.sourceRevision={revision} -X main.sourceSHA256={source_sha256}",
         "-o", str(executable), "./cmd/definition-conformance"], cwd=source, env=env, timeout=600)
    description = decode(run([str(executable), "-describe"]))
    if (description["build_id"] != build_id or description["source_sha256"] != source_sha256 or
            description["executable_sha256"] != digest(regular_file(executable, 512 << 20))):
        raise ValueError("built candidate identity mismatch")
    provenance["build_id"] = build_id
    (output / "provenance.json").write_bytes(encode(provenance))
    (output / "engine.json").write_bytes(encode(description))
    return description


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-repo", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory under the project")
    parser.add_argument("--overlay-root", type=Path, help="explicit source root for the two conformance-owned trees only")
    parser.add_argument("--source-root", type=Path, help="explicit source root for pinned source-overlay manifests")
    parser.add_argument("--source-overlay", action="append", default=[], metavar="MANIFEST=SHA256",
                        help="repeat for independently captured runtime and conformance overlay manifests")
    args = parser.parse_args()
    try:
        manifests = []
        for value in args.source_overlay:
            path, separator, pin = value.rpartition("=")
            if not separator or not path:
                raise ValueError("source overlay must be MANIFEST=SHA256")
            manifests.append((Path(path), pin))
        result = prepare(args.engine_repo, args.revision, args.output, args.overlay_root, args.source_root, manifests)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"candidate preparation: {error}\n")


if __name__ == "__main__":
    main()
