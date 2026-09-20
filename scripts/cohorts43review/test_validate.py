import copy
import unittest

from validate import validate


def valid_record():
    digest = "a" * 64
    record = {
        "status": 200,
        "declared_encoding": "utf-8",
        "original_raw_sha256": digest,
        "decoded_input_sha256": digest,
        "probe_sha256": digest,
        "headline_sha256": digest,
        "clutter_absent": True,
        "body_edges": {name: {"source_sha256": digest, "retained": True} for name in ("first", "middle", "last")},
    }
    proof = {
        "headline": {"source_present": True, "source_sha256": digest, "result_sha256": digest, "normalized_match": True},
        "author": {"source_present": False, "status": "absent in source"},
        "date": {"source_present": True, "expectedISO": "2026-09-19T00:00:00Z", "resultISO": "2026-09-19T00:00:00Z", "match": True},
        "rendered_body_sha256": digest,
    }
    return {
        "fresh_capture_records": {str(i): copy.deepcopy(record) for i in range(9)},
        "fresh_metadata_proofs": {str(i): copy.deepcopy(proof) for i in range(9)},
    }


class EvidenceValidationTests(unittest.TestCase):
    def test_complete_linked_proof(self):
        self.assertEqual(validate(valid_record())["named_edges"], 27)

    def test_missing_or_mislinked_proof(self):
        for mutation in ("identity", "headline", "author", "date", "body"):
            document = valid_record()
            proof = document["fresh_metadata_proofs"]["0"]
            if mutation == "identity":
                document["fresh_metadata_proofs"].pop("0")
            elif mutation == "headline":
                proof["headline"]["source_sha256"] = "b" * 64
            elif mutation == "author":
                proof["author"].pop("source_present")
            elif mutation == "date":
                proof["date"]["resultISO"] = "2026-09-20T00:00:00Z"
            else:
                proof.pop("rendered_body_sha256")
            with self.subTest(mutation=mutation), self.assertRaises((ValueError, KeyError)):
                validate(document)

    def test_positional_missing_and_unexplained_edges_fail(self):
        for mutation in ("array", "missing", "false", "absent-digest"):
            document = valid_record()
            record = document["fresh_capture_records"]["0"]
            if mutation == "array":
                record["body_edges"] = list(record["body_edges"].values())
            elif mutation == "missing":
                record["body_edges"].pop("first")
            elif mutation == "false":
                record["body_edges"]["first"]["retained"] = False
            else:
                record["body_edges"]["first"].pop("source_sha256")
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate(document)

    def test_explicit_non_article_removal(self):
        document = valid_record()
        edge = document["fresh_capture_records"]["0"]["body_edges"]["last"]
        edge.update(retained=False, exception={
            "classification": "intentional-non-article-removal",
            "selector": "article footer p",
            "reason": "Independent source inspection identifies this as footer navigation, not article prose.",
        })
        validate(document)
        edge["exception"].pop("reason")
        with self.assertRaises(ValueError):
            validate(document)

    def test_utc_spelling_equivalence_is_explicit(self):
        document = valid_record()
        date = document["fresh_metadata_proofs"]["0"]["date"]
        date["resultISO"] = "2026-09-19T00:00:00+00:00"
        with self.assertRaises(ValueError):
            validate(document)
        date["normalization_reason"] = "Equivalent RFC3339 UTC offset."
        validate(document)


if __name__ == "__main__":
    unittest.main()
