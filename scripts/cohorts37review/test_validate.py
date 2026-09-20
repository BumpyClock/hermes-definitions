import copy
import sys
import unittest

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import validate


class Cohort37ValidationTest(unittest.TestCase):
    def final_proof(self):
        return {
            "source": {
                "root": "article",
                "title": {"sha256": "a" * 64, "length": 10},
                "author": {"sha256": "b" * 64, "length": 0},
                "segments": [{"sha256": "c" * 64, "length": 30}],
            },
            "formats": {
                name: {
                    "checks": {
                        "definition_bound": True, "title": True, "author": True,
                        "date_published": True, "lead_image_url": True, "cover": True,
                        "body_segments": [True], "clutter_absent": [True],
                    },
                    "matched_segments": 1, "segment_count": 1,
                    "content_sha256": "d" * 64, "visible_text": {"sha256": "e" * 64},
                }
                for name in ("html", "markdown", "text")
            },
        }

    def test_final_proof_accepts_complete_source_bound_formats(self):
        validate.final_format_proof("Example", self.final_proof())

    def test_final_proof_rejects_missing_format(self):
        proof = self.final_proof()
        del proof["formats"]["text"]
        with self.assertRaises(ValueError):
            validate.final_format_proof("Example", proof)

    def test_final_proof_rejects_failed_metadata_or_body(self):
        for field, value in (("date_published", False), ("definition_bound", False),
                             ("body_segments", [False]), ("clutter_absent", [False])):
            proof = self.final_proof()
            proof["formats"]["markdown"]["checks"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate.final_format_proof("Example", proof)

    def test_final_proof_rejects_inconsistent_retention_count(self):
        proof = self.final_proof()
        proof["formats"]["html"]["matched_segments"] = 0
        with self.assertRaises(ValueError):
            validate.final_format_proof("Example", proof)

    def test_rejects_headline_flag_not_backed_by_hashes(self):
        correction = {
            "independent_oracle": {
                "capture": {"captured_at": "2026-09-19T00:00:00+00:00", "http_status": 200, "final_url": "https://example.test/article", "raw_sha256": "a" * 64,
                            "encoding": {"strict_decode": True, "decoded_utf8_sha256": "b" * 64}},
                "source": {"headline_sha256": "c" * 64, "headline_origin": "article h1",
                           "body": {"kind": "semantic-paragraphs", "normalized_sha256": "d" * 64, "normalized_length": 21,
                                    "named_edges": {name: {"sha256": "e" * 64, "length": 1}
                                                    for name in ("first", "middle", "last")}}},
                "parser": {"errors": [], "formats": {
                    name: {"headline_sha256": "c" * 64, "headline_matches_source": True,
                           "rendered_visible_text_sha256": "f" * 64, "rendered_visible_text_length": 1,
                           "named_body_edges": {edge: {"source_sha256": "e" * 64, "contained_anywhere": True}
                                                for edge in ("first", "middle", "last")}}
                    for name in ("html", "markdown", "text")
                }},
            }
        }
        valid = copy.deepcopy(correction)
        validate.all_format_proof("Example", valid)
        correction["independent_oracle"]["parser"]["formats"]["text"]["headline_matches_source"] = False
        with self.assertRaises(ValueError):
            validate.all_format_proof("Example", correction)

    def test_rejects_missing_named_body_edge(self):
        correction = {
            "independent_oracle": {
                "capture": {"captured_at": "2026-09-19T00:00:00+00:00", "http_status": 200, "final_url": "https://example.test/article", "raw_sha256": "a" * 64,
                            "encoding": {"strict_decode": True, "decoded_utf8_sha256": "b" * 64}},
                "source": {"headline_sha256": "c" * 64, "headline_origin": "article h1",
                           "body": {"kind": "semantic-paragraphs", "normalized_sha256": "d" * 64, "normalized_length": 21,
                                    "named_edges": {name: {"sha256": "e" * 64, "length": 1}
                                                    for name in ("first", "middle", "last")}}},
                "parser": {"errors": [], "formats": {}},
            }
        }
        with self.assertRaises(ValueError):
            validate.all_format_proof("Example", correction)


if __name__ == "__main__":
    unittest.main()
