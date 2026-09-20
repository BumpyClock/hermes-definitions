import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import verify_final


class FinalEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name).resolve()
        for name in ("definitions", "fixtures", "evidence"):
            shutil.copytree(verify_final.ROOT / name, cls.root / name)
        cls.final = cls.root / "evidence/qualification/final"
        cls.source = json.loads((cls.final / "manifest.json").read_text())["source"]

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def reject_report_change(self, change, message):
        path = self.final / "conformance-report.json"
        data = path.read_bytes()
        report = json.loads(data)
        change(report)
        path.write_text(json.dumps(report))
        try:
            with patch.object(verify_final, "source_identity", return_value=self.source):
                with self.assertRaisesRegex(ValueError, message):
                    verify_final.verify(self.root)
        finally:
            path.write_bytes(data)

    def test_retained_final_matches_canonical_corpus(self):
        result = verify_final.verify()
        self.assertEqual(result["case_format_runs"], 687)
        self.assertFalse(result["production_eligible"])

    def test_dropped_case_fails(self):
        self.reject_report_change(lambda report: report["cases"].pop(), "case/format coverage")

    def test_failed_assertion_fails(self):
        self.reject_report_change(lambda report: report["cases"][0]["failures"].append("lost body"),
                                  "case/format coverage")

    def test_production_claim_fails(self):
        self.reject_report_change(lambda report: report.update(production_eligible=True),
                                  "conformance boundary")

    def test_previous_observation_tampering_fails(self):
        path = self.root / "evidence/qualification/history/bc6d186/historical-observations.json"
        data = path.read_bytes()
        path.write_bytes(data + b" ")
        try:
            with patch.object(verify_final, "source_identity", return_value=self.source):
                with self.assertRaisesRegex(ValueError, "previous historical observations changed"):
                    verify_final.verify(self.root)
        finally:
            path.write_bytes(data)


if __name__ == "__main__":
    unittest.main()
