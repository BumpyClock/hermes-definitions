#!/usr/bin/env python3
"""Prove current-layout selector repairs without generic fallback."""

import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT.parent / "hermes/bin/full-transition-structured41-candidate/source"
ARTIFACT = ROOT.parent / "hermes/bin/issue37-cohortA-content-repairs-v8"
LEGACY_NEW_GROUPS = {"ScanNetsecurityNeJpExtractor": 2}
CASES = [
    ("CBSSportsExtractor", "definitions/www.cbssports.com.yaml",
     "fixtures/CBSSportsExtractor/current-live-intro.html", "https://www.cbssports.com/issue37/current-live-intro",
     ["CBSSportsExtractor primary paragraph.", "CBSSportsExtractor closing paragraph."], []),
    ("BloggerExtractor", "definitions/blogspot.com.yaml",
     "fixtures/BloggerExtractor/current-modern-post.html", "https://nekoinfolabo.blogspot.com/issue37/current-modern-post",
     ["BloggerExtractor primary paragraph.", "BloggerExtractor closing paragraph."], []),
    ("TimesofindiaExtractor", "definitions/timesofindia.indiatimes.com.yaml",
     "fixtures/TimesofindiaExtractor/current-article-br.html", "https://timesofindia.indiatimes.com/issue37/current-article-br",
     ["TimesofindiaExtractor primary text.", "TimesofindiaExtractor closing text."], ["TOI_POLL_NOISE"]),
    ("PopSugarExtractor", "definitions/www.popsugar.com.yaml",
     "fixtures/PopSugarExtractor/current-article.html", "https://www.popsugar.com/issue37/current-article",
     ["PopSugarExtractor primary paragraph.", "PopSugarExtractor closing paragraph."], []),
    ("InquisitrExtractor", "definitions/www.inquisitr.com.yaml",
     "fixtures/InquisitrExtractor/current-article.html", "https://www.inquisitr.com/issue37/current-article",
     ["InquisitrExtractor primary paragraph.", "InquisitrExtractor closing paragraph."], []),
    ("ScanNetsecurityNeJpExtractor", "definitions/scan.netsecurity.ne.jp.yaml",
     "fixtures/ScanNetsecurityNeJpExtractor/current-horizontal.html", "https://scan.netsecurity.ne.jp/issue37/current-horizontal",
     ["ScanNetsecurityNeJpExtractor primary paragraph.", "ScanNetsecurityNeJpExtractor closing paragraph."], ["SCAN_CURRENT_ASIDE_NOISE"]),
    ("WwwIpaGoJpExtractor", "definitions/www.ipa.go.jp.yaml",
     "fixtures/WwwIpaGoJpExtractor/current-main-content.html", "https://www.ipa.go.jp/issue37/current-main-content",
     ["WwwIpaGoJpExtractor primary paragraph.", "WwwIpaGoJpExtractor closing paragraph."], ["IPA_CURRENT_DATE_NOISE"]),
    ("WesternJournalismExtractor", "definitions/www.westernjournalism.com.yaml",
     "fixtures/WesternJournalismExtractor/current-single-post.html", "https://www.westernjournalism.com/issue37/current-single-post",
     ["WesternJournalismExtractor primary paragraph.", "WesternJournalismExtractor closing paragraph."], ["WESTERN_CURRENT_AD_NOISE"]),
]


def main():
    if ARTIFACT.exists():
        raise SystemExit("refusing to replace persistent artifact")
    source_copy = ARTIFACT / "source"
    shutil.copytree(SOURCE, source_copy)
    helper = source_copy / "cmd/cohort37contentproof/main.go"
    helper.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/cohorts37review/content_no_fallback.go.tmpl", helper)
    executable = ARTIFACT / "content-no-fallback"
    subprocess.run(["go", "build", "-o", executable, "./cmd/cohort37contentproof"], cwd=source_copy, check=True)
    results = {}
    for identifier, definition, fixture, url, contains, excludes in CASES:
        current = ARTIFACT / identifier / "current"
        legacy = ARTIFACT / identifier / "legacy"
        current.mkdir(parents=True)
        legacy.mkdir()
        source = json.loads((ROOT / definition).read_text())
        shutil.copyfile(ROOT / definition, current / Path(definition).name)
        source["content"]["groups"] = source["content"]["groups"][LEGACY_NEW_GROUPS.get(identifier, 1):]
        (legacy / Path(definition).name).write_text(json.dumps(source, indent=2) + "\n")
        output = subprocess.run(
            [executable, "-current-definitions", current, "-legacy-definitions", legacy, "-fixture", ROOT / fixture,
             "-url", url, "-contains", ",".join(contains), "-excludes", ",".join(excludes)],
            check=True, text=True, capture_output=True,
        ).stdout
        results[identifier] = json.loads(output)
    report = ARTIFACT / "results.json"
    report.write_text(json.dumps({"protocol": 1, "generic_fallback": False, "results": results}, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
