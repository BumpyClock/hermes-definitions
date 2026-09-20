import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent))
import qualify
sys.path.insert(0, str(qualify.ROOT / "scripts/migration"))
from artifacts import load_artifact


class QualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name).resolve()
        for name in ("inventory", "definitions", "evidence"):
            shutil.copytree(qualify.ROOT / name, cls.root / name)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_full_inventory_is_disjoint_and_complete(self):
        spec, matrix = qualify.reconcile(self.root)
        self.assertEqual(len(spec["definitions"]), 125)
        self.assertEqual(matrix["counts"], {"fresh-validated": 44, "fresh-capture-only": 16,
                                           "repaired": 27, "current-layout-unverified": 38})
        self.assertFalse(matrix["production_approved"])
        self.assertTrue(all(source["formats"] == qualify.FORMATS for source in spec["case_sources"]))

    def test_unreconciled_addition_fails(self):
        path = self.root / "definitions/unaccounted.yaml"
        path.write_text("schema: 1")
        try:
            with self.assertRaisesRegex(ValueError, "additions or omissions"):
                qualify.reconcile(self.root)
        finally:
            path.unlink()

    def test_omitted_definition_fails(self):
        path = self.root / "definitions/bbc.yaml"
        data = path.read_bytes()
        path.unlink()
        try:
            with self.assertRaisesRegex(ValueError, "additions or omissions"):
                qualify.reconcile(self.root)
        finally:
            path.write_bytes(data)

    def test_duplicate_member_fails(self):
        path = self.root / "evidence/cohorts/43.json"
        data = path.read_bytes()
        doc = json.loads(data)
        doc["members"].append(doc["members"][0])
        path.write_text(json.dumps(doc))
        try:
            with self.assertRaisesRegex(ValueError, "duplicate members"):
                qualify.reconcile(self.root)
        finally:
            path.write_bytes(data)

    def test_missing_output_format_fails(self):
        with self.assertRaisesRegex(ValueError, "missing output format"):
            qualify.accepted_formats({"html": {"matches": [True]}}, "matches", "site")

    def test_false_retention_fails(self):
        outputs = {name: {"matches": [True]} for name in qualify.FORMATS}
        outputs["markdown"]["matches"] = [True, False]
        with self.assertRaisesRegex(ValueError, "unresolved source retention"):
            qualify.accepted_formats(outputs, "matches", "site")

    def test_failed_dom_proof_cannot_claim_success(self):
        record = json.loads((self.root / "evidence/sites/DeadlineExtractor.json").read_text())
        qualify.validate_dom(record)
        record = copy.deepcopy(record)
        record["freshattempts"][-1]["yaml_parser"]["formats"]["text"]["paragraph_sha256_match"][0] = False
        with self.assertRaisesRegex(ValueError, "unresolved source retention"):
            qualify.validate_dom(record)

    def test_retained_artifact_tampering_fails(self):
        index = json.loads((self.root / "evidence/artifacts/index.json").read_text())
        source, pin = next(iter(index["sources"].items()))
        load_artifact(self.root, source, pin)
        path = self.root / "evidence/artifacts" / (pin + ".json")
        data = path.read_bytes()
        path.write_bytes(data + b" ")
        try:
            with self.assertRaisesRegex(ValueError, "digest differs"):
                load_artifact(self.root, source, pin)
        finally:
            path.write_bytes(data)

    def test_unretained_artifact_never_falls_back_to_machine_path(self):
        with self.assertRaisesRegex(ValueError, "not retained"):
            load_artifact(self.root, "../hermes/bin/unreviewed.json", "a" * 64)

    @unittest.skipUnless(os.environ.get("HERMES_HOST_AUDIT"), "requires explicitly prepared host-audit binary")
    def test_real_matcher_rejects_lost_wikipedia_apex(self):
        path = self.root / "definitions/wikipedia.yaml"
        data = path.read_bytes()
        path.write_bytes(data.replace(b"hosts: [wikipedia.org, '*.wikipedia.org']",
                                      b"hosts: ['*.wikipedia.org']"))
        try:
            result = subprocess.run([os.environ["HERMES_HOST_AUDIT"], str(self.root),
                                     str(self.root / "evidence/qualification/matrix.json")],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"WikipediaExtractor: wikipedia.org does not select", result.stderr)
        finally:
            path.write_bytes(data)


if __name__ == "__main__":
    unittest.main()
