"""Capture and verify explicitly selected source files without committing or copying a dirty tree."""

import argparse
import json
from pathlib import Path

from protocol import (HEX, IDENTIFIER, MAX_ENTRIES, MAX_JSON, MAX_PAYLOAD, decode,
                      digest, encode, fields, file_records, pinned_revision,
                      regular_file, run, safe_name)


def source_names(names, allow_empty=False):
    if type(names) is not list or (not names and not allow_empty) or len(names) > MAX_ENTRIES:
        raise ValueError("overlay requires an explicit bounded file list")
    for name in names:
        safe_name(name)
    if names != sorted(set(names)) or len({name.lower() for name in names}) != len(names):
        raise ValueError("overlay paths must be sorted, unique and free of case-folded collisions")
    return names


def deletion_names(names):
    return source_names(names, allow_empty=True)


def stable_read(path):
    before = path.lstat()
    data = regular_file(path)
    after = path.lstat()
    signature = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    if signature(before) != signature(after):
        raise ValueError(f"source changed during capture: {path}; explicitly retry")
    return data, signature(after)


def stable_files(root, names):
    root = Path(root)
    files, signatures = {}, {}
    for name in source_names(names, allow_empty=True):
        files[name], signatures[name] = stable_read(root / name)
        if sum(map(len, files.values())) > MAX_PAYLOAD:
            raise ValueError("source overlay exceeds payload limit")
    for name in names:
        data, signature = stable_read(root / name)
        if data != files[name] or signature != signatures[name]:
            raise ValueError(f"source changed during capture: {name}; explicitly retry")
    return files


def base_regular_file(root, revision, name):
    entry = run(["git", "-C", str(root), "ls-tree", revision, "--", name]).decode().rstrip("\n")
    if not entry:
        raise ValueError(f"deleted source path is absent from pinned base: {name}")
    metadata, separator, listed = entry.partition("\t")
    fields = metadata.split()
    if separator != "\t" or listed != name or len(fields) != 3 or fields[0] not in ("100644", "100755") or fields[1] != "blob":
        raise ValueError(f"deleted source path is not a pinned regular file: {name}")


def validate_deletions(root, revision, deletions):
    root = Path(root).absolute()
    for name in deletions:
        base_regular_file(root, revision, name)
        path = root / name
        for parent in (path, *path.parents):
            if parent.is_symlink():
                raise ValueError(f"linked deleted source path: {name}")
            if parent == root:
                break
        if path.exists() or path.is_symlink():
            raise ValueError(f"deleted source path remains in selected source: {name}")


def capture(root, revision, name, paths, deletions=None):
    pinned_revision(root, revision)
    if not IDENTIFIER.fullmatch(name):
        raise ValueError("invalid overlay name")
    deletions = deletion_names([] if deletions is None else deletions)
    paths = source_names(paths, allow_empty=bool(deletions))
    folded = {path.lower() for path in paths}
    if any(path.lower() in folded for path in deletions):
        raise ValueError("source overlay cannot add and delete the same path")
    validate_deletions(root, revision, deletions)
    files = stable_files(root, paths)
    return {"protocol": 1, "name": name, "base_revision": revision,
            "files": file_records(files), "deletions": deletions}


def verify(root, revision, manifests):
    selected, deleted, provenance, seen_names = {}, {}, [], set()
    for path, expected in manifests:
        if not HEX.fullmatch(expected):
            raise ValueError("explicit source-overlay manifest SHA-256 required")
        data = regular_file(path, MAX_JSON)
        if digest(data) != expected:
            raise ValueError("source-overlay manifest digest mismatch")
        manifest = decode(data)
        fields(manifest, ("protocol", "name", "base_revision", "files"), optional=("deletions",))
        if (type(manifest["protocol"]) is not int or manifest["protocol"] != 1 or
                type(manifest["name"]) is not str or not IDENTIFIER.fullmatch(manifest["name"]) or
                manifest["name"] in seen_names or manifest["base_revision"] != revision or
                type(manifest["files"]) is not list):
            raise ValueError("invalid source-overlay protocol, name or base revision")
        seen_names.add(manifest["name"])
        names = []
        for record in manifest["files"]:
            fields(record, ("path", "size", "sha256"))
            if (type(record["size"]) is not int or record["size"] <= 0 or
                    type(record["sha256"]) is not str or not HEX.fullmatch(record["sha256"])):
                raise ValueError("invalid source-overlay file record")
            names.append(record["path"])
        deletions = deletion_names(manifest.get("deletions", []))
        names = source_names(names, allow_empty=bool(deletions))
        folded_names = {name.lower() for name in names}
        if any(name.lower() in folded_names for name in deletions):
            raise ValueError("source overlay cannot add and delete the same path")
        contents = stable_files(root, names)
        if file_records(contents) != manifest["files"]:
            raise ValueError(f"source overlay {manifest['name']} changed since capture; recapture explicitly")
        for name in names:
            if name.lower() in {path.lower() for path in selected} or name.lower() in {path.lower() for path in deleted}:
                raise ValueError(f"overlapping source overlays: {name}")
        selected.update(contents)
        for name in deletions:
            if name.lower() in {path.lower() for path in selected} or name.lower() in {path.lower() for path in deleted}:
                raise ValueError(f"overlapping source overlays: {name}")
            deleted[name] = manifest["name"]
        validate_deletions(root, revision, deletions)
        provenance.append({"name": manifest["name"], "manifest_sha256": expected,
                           "files": manifest["files"], "deletions": deletions})
    if not selected and not deleted:
        raise ValueError("no explicit source overlays selected")
    # Recheck the combined set so changing an earlier overlay during later reads cannot slip through.
    if stable_files(root, sorted(selected)) != selected:
        raise ValueError("source changed while verifying overlays; explicitly retry")
    validate_deletions(root, revision, sorted(deleted))
    return selected, provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--base-revision", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--paths", type=Path, required=True, help="JSON array of exact relative source paths")
    parser.add_argument("--deletions", type=Path, help="JSON array of exact pinned-base paths removed from selected source")
    parser.add_argument("--output", type=Path, required=True, help="new project-local manifest file")
    args = parser.parse_args()
    try:
        paths = decode(regular_file(args.paths, MAX_JSON))
        deletions = decode(regular_file(args.deletions, MAX_JSON)) if args.deletions else []
        manifest = capture(args.source_root, args.base_revision, args.name, paths, deletions)
        data = encode(manifest)
        with args.output.open("xb") as output:
            output.write(data)
        print(json.dumps({"name": args.name, "manifest_sha256": digest(data),
                          "files": len(manifest["files"]), "deletions": len(manifest["deletions"])}))
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(1, f"source overlay: {error}\n")


if __name__ == "__main__":
    main()
