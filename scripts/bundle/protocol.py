"""Protocol-1 local candidate helpers. No release discovery or network access."""

import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path

PROTOCOL = 1
CONTRACT = "hermes-local-definitions-v1"
MAX_JSON = 2 << 20
MAX_FILE = 8 << 20
MAX_PAYLOAD = 64 << 20
MAX_ENTRIES = 4096
HEX = re.compile(r"[0-9a-f]{64}\Z")
REVISION = re.compile(r"[0-9a-f]{40}\Z")
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}\Z")
COMPONENT = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*(?:\.[a-zA-Z0-9_-]+)*\Z")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def decode(data):
    if len(data) > MAX_JSON:
        raise ValueError("JSON byte limit exceeded")
    value = json.loads(data, object_pairs_hook=pairs,
                       parse_constant=lambda value: fail(f"invalid JSON constant: {value}"))

    def check(item, depth=0):
        if depth > 20 or item is None:
            raise ValueError("JSON null or excess nesting is unsupported")
        if isinstance(item, dict):
            for child in item.values():
                check(child, depth + 1)
        if isinstance(item, list):
            for child in item:
                check(child, depth + 1)
    check(value)
    return value


def fail(message):
    raise ValueError(message)


def fields(value, required, optional=()):
    if type(value) is not dict or set(value) - set(required) - set(optional) or set(required) - set(value):
        raise ValueError(f"expected object fields {sorted(required)}, optional {sorted(optional)}")


def safe_name(name):
    if type(name) is not str or len(name) > 99:
        raise ValueError(f"invalid relative path: {name!r}")
    if not all(COMPONENT.fullmatch(part) for part in name.split("/")):
        raise ValueError(f"unsafe relative path: {name!r}")
    return name


def payload_paths(names):
    seen = {}
    for name in names:
        safe_name(name)
        parts = name.split("/")
        if not (name in ("conformance.json", "coverage.json") or
                (len(parts) == 2 and parts[0] == "definitions" and name.endswith(".yaml")) or
                (len(parts) == 3 and parts[0] == "fixtures" and name.endswith(".html"))):
            raise ValueError(f"unsupported payload path: {name}")
        folded = name.lower()
        if folded in seen:
            raise ValueError(f"case-folded payload path collision: {seen[folded]} and {name}")
        seen[folded] = name


def regular_file(path, limit=MAX_FILE):
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        if parent.is_symlink():
            raise ValueError(f"symlink input: {parent}")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError(f"expected regular bounded file: {path}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"file grew beyond limit: {path}")
    return data


def local_input(root, name):
    return regular_file(Path(root) / safe_name(name))


def run(command, cwd=None, timeout=180, env=None):
    result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=timeout, env=env, check=False)
    if result.returncode:
        raise ValueError(f"{command[0]} failed ({result.returncode}): {result.stderr.decode(errors='replace')[-8000:]}")
    return result.stdout


def pinned_revision(repository, revision):
    if not REVISION.fullmatch(revision):
        raise ValueError("source revision must be a full immutable 40-character commit, not a branch/tag")
    actual = run(["git", "-C", str(repository), "rev-parse", "--verify", revision + "^{commit}"]).decode().strip()
    if actual != revision:
        raise ValueError("source revision mismatch")
    return revision


def file_records(files):
    return [{"path": name, "sha256": digest(data), "size": len(data)} for name, data in sorted(files.items())]


def offline_environment(work):
    env = os.environ.copy()
    env.update(GOPROXY="off", GOSUMDB="off", GOWORK="off", GOFLAGS="")
    # All compiler scratch files stay under the explicitly supplied project work directory.
    scratch = Path(work).absolute() / "go-work"
    scratch.mkdir()
    env.update(TMPDIR=str(scratch), GOTMPDIR=str(scratch))
    return env
