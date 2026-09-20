import copy
import os
import unittest
from pathlib import Path

import bundle
import protocol
import test_bundle as support


@unittest.skipUnless(all(os.environ.get(name) for name in (
    "HERMES_CANDIDATE_ENGINE", "HERMES_CANDIDATE_RECEIPT", "HERMES_DEFINITIONS_REVISION")),
    "requires explicit current-runtime candidate artifacts; never fetches")
class CombinedConformanceTests(support.LocalWork):
    def setUp(self):
        super().setUp()
        self.engine = Path(os.environ["HERMES_CANDIDATE_ENGINE"])
        self.receipt = Path(os.environ["HERMES_CANDIDATE_RECEIPT"])
        self.revision = os.environ["HERMES_DEFINITIONS_REVISION"]
        self.spec = support.ROOT / "scripts/bundle/current-pilot.json"

    def prepare(self, name):
        report = bundle.prepare(support.ROOT, self.revision, self.spec, "current-pilot-1", "pilot",
                                self.work / name, self.engine, self.receipt)
        self.assertTrue(report["passed"], report)
        return report

    def check(self, name, manifest, files, engine=None, receipt=None):
        archive = bundle.archive_bytes(files)
        pin = protocol.digest(archive)
        manifest = copy.deepcopy(manifest)
        manifest["files"] = protocol.file_records(files)
        manifest["archive"] = {"name": f"definitions-{manifest['version']}-{pin}.tar",
                               "size": len(archive), "format": "ustar-v1", "sha256": pin}
        manifest_data = protocol.encode(manifest)
        path, archive_path = self.work / (name + ".json"), self.work / (name + ".tar")
        path.write_bytes(manifest_data)
        archive_path.write_bytes(archive)
        return bundle.conformance(engine or self.engine, receipt or self.receipt, path,
                                  protocol.digest(manifest_data), archive_path, pin, self.work / (name + "-loaded"))

    def base(self):
        self.prepare("base")
        manifest = protocol.decode((self.work / "base/manifest.json").read_bytes())
        _, files, _ = bundle.collect(support.ROOT, self.spec)
        return manifest, files

    def test_combined_real_public_api_formats_and_reproducibility(self):
        first, second = self.prepare("first"), self.prepare("second")
        self.assertEqual(first, second)
        self.assertEqual(len(first["cases"]), 12)
        self.assertEqual({row["format"] for row in first["cases"]}, {"html", "markdown", "text"})
        self.assertEqual({row["definition"] for row in first["cases"]}, {"definitions/bbc.yaml", "definitions/nytimes.yaml"})
        self.assertEqual(first["http_operations"], 0)
        self.assertFalse(first["production_eligible"])
        for path in (self.work / "first").iterdir():
            if path.is_file():
                self.assertEqual(path.read_bytes(), (self.work / "second" / path.name).read_bytes())

    def test_missing_transform_and_condition_declarations_fail(self):
        manifest, files = self.base()
        missing = copy.deepcopy(manifest)
        missing["engine"]["operations"].remove("transform.string.replace")
        report = self.check("missing-transform", missing, files)
        self.assertFalse(report["passed"])
        self.assertIn('missing required operation declaration "transform.string.replace"', report["errors"][0])
        marker = b"      string.replace:\n"
        self.assertIn(marker, files["definitions/nytimes.yaml"])
        files["definitions/nytimes.yaml"] = files["definitions/nytimes.yaml"].replace(
            marker, b"      when:\n        - exists: {attribute: src}\n" + marker, 1)
        report = self.check("missing-condition", manifest, files)
        self.assertFalse(report["passed"])
        self.assertIn('missing required operation declaration "condition.exists"', report["errors"][0])
        manifest["engine"]["operations"].append("condition.exists")
        manifest["engine"]["operations"].sort()
        report = self.check("declared-condition", manifest, files)
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["http_operations"], 0)

    def test_broken_format_specific_contains_reports_definition_fixture_and_format(self):
        manifest, files = self.base()
        suite = protocol.decode(files["conformance.json"])
        case = next(case for case in suite["cases"] if case["definition"] == "definitions/nytimes.yaml")
        for format in ("html", "markdown"):
            case["contains"][format][0] = "deliberately missing URL fragment"
        files["conformance.json"] = protocol.encode(suite)
        report = self.check("broken-contains", manifest, files)
        self.assertFalse(report["passed"])
        failed = [row for row in report["cases"] if row["failures"]]
        self.assertEqual(len(failed), 2)
        self.assertEqual({row["format"] for row in failed}, {"html", "markdown"})
        for row in failed:
            self.assertEqual(row["definition"], case["definition"])
            self.assertEqual(row["fixture"], case["fixture"])
            self.assertEqual(row["id"], case["id"])
            self.assertIn("required substring", row["failures"][0])
        self.assertEqual(report["http_operations"], 0)

    @unittest.skipUnless(os.environ.get("HERMES_OLD_CANDIDATE_ENGINE") and os.environ.get("HERMES_OLD_CANDIDATE_RECEIPT"),
                         "requires explicitly supplied pre-transform engine candidate")
    def test_old_engine_rejects_available_scalar_bundle_even_with_schema_one(self):
        manifest, files = self.base()
        report = self.check("old-engine", manifest, files,
                            Path(os.environ["HERMES_OLD_CANDIDATE_ENGINE"]),
                            Path(os.environ["HERMES_OLD_CANDIDATE_RECEIPT"]))
        self.assertFalse(report["passed"])
        self.assertIn('unsupported required operation "transform.string.replace"', report["errors"][0])
        self.assertEqual(report["cases"], [])


if __name__ == "__main__":
    unittest.main()
