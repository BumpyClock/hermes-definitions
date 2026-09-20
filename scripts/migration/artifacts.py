"""Read retained, content-addressed proof JSON without machine-local fallbacks."""

import hashlib
import json
from pathlib import Path
import re


def load_artifact(root, source, sha256):
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("proof artifact requires a SHA-256")
    directory = Path(root) / "evidence/artifacts"
    index = json.loads((directory / "index.json").read_text())
    if index.get("protocol") != 1 or index["sources"].get(source) != sha256:
        raise ValueError(f"proof artifact is not retained: {source}")
    path = directory / (sha256 + ".json")
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"proof artifact is unavailable: {source}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"proof artifact digest differs: {source}")
    return json.loads(data)
