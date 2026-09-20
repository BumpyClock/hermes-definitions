#!/usr/bin/env python3
"""Record the RPS prepared-meta repair with generic fallback disabled."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[2]
ENGINE_SOURCE = ROOT.parent / "hermes/bin/full-transition-structured41-candidate/source"
ARTIFACT = ROOT.parent / "hermes/bin/issue37-cohortA-correction-paired-v4"
SOURCE_COPY = ARTIFACT / "source"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def legacy_definition():
    source = json.loads((ROOT / "definitions/www.rockpapershotgun.com.yaml").read_text())
    alternatives = source["metadata"]["lead_image_url"]
    if alternatives[:2] != [
        {"attribute": {"selector": 'meta[name="og:image"]', "name": "value"}},
        {"attribute": {"selector": 'meta[property="og:image"]', "name": "content"}},
    ]:
        raise ValueError("current RPS lead-image rule does not match the reviewed repair")
    source["metadata"]["lead_image_url"] = alternatives[1:]
    return json.dumps(source, indent=2) + "\n"


def main():
    if ARTIFACT.exists():
        raise SystemExit(f"refusing to replace persistent artifact: {ARTIFACT}")
    shutil.copytree(ENGINE_SOURCE, SOURCE_COPY)
    helper = SOURCE_COPY / "cmd/cohort37pairedproof/main.go"
    helper.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/cohorts37review/paired_no_fallback.go.tmpl", helper)

    current = ARTIFACT / "current-definitions"
    legacy = ARTIFACT / "legacy-definitions"
    current.mkdir()
    legacy.mkdir()
    shutil.copyfile(ROOT / "definitions/www.rockpapershotgun.com.yaml", current / "www.rockpapershotgun.com.yaml")
    (legacy / "www.rockpapershotgun.com.yaml").write_text(legacy_definition())
    executable = ARTIFACT / "paired-no-fallback"
    subprocess.run(["go", "build", "-o", executable, "./cmd/cohort37pairedproof"], cwd=SOURCE_COPY, check=True)

    fixture = ROOT / "fixtures/WwwRockpapershotgunComExtractor/rps-prepared-meta.html"
    output = subprocess.run(
        [executable, "-current-definitions", current, "-legacy-definitions", legacy,
         "-fixture", fixture, "-url", "https://www.rockpapershotgun.com/issue37/prepared-meta-boundary"],
        check=True, text=True, capture_output=True,
    ).stdout
    payload = {
        "protocol": 1,
        "generic_fallback": False,
        "engine_source": str(ENGINE_SOURCE.relative_to(ROOT.parent)),
        "engine_source_sha256": "76bfdba293f00e98b4046f1dacf856c51309cc2c4236da801634e227486f593a",
        "fixture": str(fixture.relative_to(ROOT)),
        "fixture_sha256": sha256(fixture),
        "current_definition_sha256": sha256(current / "www.rockpapershotgun.com.yaml"),
        "legacy_definition_sha256": sha256(legacy / "www.rockpapershotgun.com.yaml"),
        "results": json.loads(output),
    }
    report = ARTIFACT / "paired-results.json"
    report.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"path": str(report), "sha256": sha256(report)}, sort_keys=True))


if __name__ == "__main__":
    main()
