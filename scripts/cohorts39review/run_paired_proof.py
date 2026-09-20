#!/usr/bin/env python3
"""Run Issue 39 legacy/current custom-rule proof with generic fallback disabled."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[2]
ENGINE_SOURCE = ROOT.parent / "hermes/bin/full-transition-date-candidate/source"
LEGACY_DEFINITIONS = ROOT.parent / "hermes/bin/issue39-parent-verified/loaded-definitions"
SOURCE_COPY = ROOT / "bin/issue39-cohortD-paired-proof-v2-source"
ARTIFACT = ROOT / "bin/issue39-cohortD-paired-proof-v2"


def main():
    if SOURCE_COPY.exists() or ARTIFACT.exists():
        raise SystemExit("paired-proof source copy or artifact already exists; select a new proof version")
    cases = json.loads((ROOT / "scripts/cohorts39review/paired_cases.json").read_text())
    shutil.copytree(ENGINE_SOURCE, SOURCE_COPY)
    helper = SOURCE_COPY / "cmd/cohort39pairedproof/main.go"
    helper.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/cohorts39review/paired_no_fallback.go.tmpl", helper)
    ARTIFACT.mkdir()

    current_root = ARTIFACT / "current-definitions"
    legacy_root = ARTIFACT / "legacy-equivalent-definitions"
    current_root.mkdir()
    legacy_root.mkdir()
    executable = ARTIFACT / "paired-no-fallback"
    subprocess.run(["go", "build", "-o", executable, "./cmd/cohort39pairedproof"], cwd=SOURCE_COPY, check=True)

    results = {}
    for case in cases:
        identifier = case["id"]
        current = current_root / identifier
        legacy = legacy_root / identifier
        current.mkdir()
        legacy.mkdir()
        filename = Path(case["definition"]).name
        shutil.copyfile(ROOT / case["definition"], current / filename)
        shutil.copyfile(LEGACY_DEFINITIONS / filename, legacy / filename)
        completed = subprocess.run(
            [
                executable,
                "-current-definitions", current,
                "-legacy-definitions", legacy,
                "-fixture", ROOT / case["fixture"],
                "-url", case["url"],
                "-contains", ",".join(case["contains"]),
                "-excludes", ",".join(case["excludes"]),
            ],
            check=True,
            text=True,
            capture_output=True,
        )
        results[identifier] = {
            **json.loads(completed.stdout),
            "fixture": case["fixture"],
            "url": case["url"],
            "current_definition": str((current / filename).relative_to(ROOT)),
            "legacy_definition": str((legacy / filename).relative_to(ROOT)),
        }
    payload = {
        "protocol": 1,
        "engine_source_copy": str(SOURCE_COPY.relative_to(ROOT)),
        "engine_source_sha256": "e6eef232bff995a187d5faa1db725c5384a9a7c94ae6c850769ff01a71789c1c",
        "generic_fallback": False,
        "results": results,
    }
    output = ARTIFACT / "paired-results.json"
    output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({
        "path": str(output.relative_to(ROOT)),
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "results": results,
    }, indent=2))


if __name__ == "__main__":
    main()
