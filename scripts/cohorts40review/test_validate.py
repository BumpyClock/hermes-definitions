import unittest

import validate


def record():
    return {
        "registry_id": "Synthetic",
        "fresh": {
            "status": "fresh-validated",
            "authoritative_evidence": "fresh.reconciliation",
            "reconciliation": {"first": {"present_in_output": True}},
        },
    }


class AcceptanceAssertions(unittest.TestCase):
    def test_current_proof_passes(self):
        self.assertTrue(validate.validate(record())["accepted"])

    def test_word_count_cannot_hide_failed_retention(self):
        data = record()
        data["fresh"]["reviewed_expected"] = {"word_count": 1000}
        data["fresh"]["source_output_comparison"] = {"last": {"present_in_output": False}}
        with self.assertRaisesRegex(ValueError, "active retention failure"):
            validate.validate(data)

    def test_current_reconciliation_failure_is_rejected(self):
        data = record()
        data["fresh"]["reconciliation"]["first"]["present_in_output"] = False
        with self.assertRaisesRegex(ValueError, "active retention failure"):
            validate.validate(data)

    def test_capture_http_status_does_not_hide_a_top_level_fresh_claim(self):
        data = record()
        data["status"] = "fresh-validated"
        data["fresh"]["status"] = 200
        data["fresh"]["reconciliation"]["first"]["present_in_output"] = False
        with self.assertRaisesRegex(ValueError, "active retention failure"):
            validate.validate(data)

    def test_expected_noise_absence_must_be_proven(self):
        data = record()
        data["fresh"]["source_output_comparison"] = {"noise": {"expected_absent": True, "output_present": True}}
        with self.assertRaisesRegex(ValueError, "clutter absence"):
            validate.validate(data)

    def test_explicit_history_does_not_contradict_current_proof(self):
        data = record()
        data["fresh"]["historical_probes"] = {"old": {"present_in_output": False}}
        self.assertTrue(validate.validate(data)["accepted"])

    def test_moving_old_failures_is_not_a_new_proof(self):
        data = record()
        del data["fresh"]["reconciliation"]
        with self.assertRaisesRegex(ValueError, "invalid evidence pointer"):
            validate.validate(data)

    def test_access_exception_is_not_fresh_acceptance(self):
        data = record()
        data["fresh"]["status"] = "current-layout-unverified"
        self.assertFalse(validate.validate(data)["accepted"])


if __name__ == "__main__":
    unittest.main()
