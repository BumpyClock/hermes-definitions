#!/usr/bin/env python3
"""Regression tests for Issue 39 evidence validation."""

import sys
import unittest

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import validate


def fresh_record():
    return {
        "id": "AppleNewsroomExtractor",
        "status": "fresh-validated",
        "independent_capture_2026_09_19": {
            "capture": {
                "http_status": 200,
                "final_url": "https://www.apple.com/newsroom/article/",
                "raw_sha256": "a" * 64,
                "decoded_utf8_sha256": "b" * 64,
            },
            "source": {
                "headline": "Independent headline",
                "body_kind": "paragraphs",
                "paragraph_sha256": ["c" * 64],
            },
            "parser": {
                "formats": {
                    output_format: {
                        "headline_matches_source": True,
                        "source_parts_present_anywhere": [True],
                    }
                    for output_format in ("html", "markdown", "text")
                }
            },
        },
    }


class ValidationRegressionTest(unittest.TestCase):
    def test_rejects_presence_only_paragraph_flags(self):
        record = fresh_record()
        record["independent_capture_2026_09_19"]["source"].pop("paragraph_sha256")
        with self.assertRaises(SystemExit):
            validate.require_fresh_proof(record["id"], record)

    def test_rejects_wrong_headline_even_when_body_matches(self):
        record = fresh_record()
        record["independent_capture_2026_09_19"]["parser"]["formats"]["text"]["headline_matches_source"] = False
        with self.assertRaises(SystemExit):
            validate.require_fresh_proof(record["id"], record)

    def test_accepts_normalized_nonparagraph_body_proof(self):
        record = fresh_record()
        source = record["independent_capture_2026_09_19"]["source"]
        source.clear()
        source.update({
            "headline": "Independent headline",
            "body_kind": "normalized-body-text",
            "normalized_body_sha256": "d" * 64,
            "normalized_body_length": 40,
        })
        validate.require_fresh_proof(record["id"], record)

    def test_rejects_repair_reclassified_as_fresh(self):
        with self.assertRaises(SystemExit):
            validate.require_repair_proof("GeniusExtractor", {}, "fresh-validated")

    def test_rejects_repair_with_generic_fallback(self):
        result = {
            "definitions_configured": True,
            "fallback": True,
            "content_type": "html",
            "legacy": {"content_empty": True, "content_length": 0},
            "current": {
                "content_empty": False,
                "content_length": 10,
                "contains": [True],
                "excludes": [True],
            },
        }
        with self.assertRaises(SystemExit):
            validate.require_paired_result("GeniusExtractor", result)

    def test_rejects_repair_without_legacy_run(self):
        result = {
            "definitions_configured": True,
            "fallback": False,
            "content_type": "html",
            "current": {
                "content_empty": False,
                "content_length": 10,
                "contains": [True],
                "excludes": [True],
            },
        }
        with self.assertRaises(SystemExit):
            validate.require_paired_result("GeniusExtractor", result)


if __name__ == "__main__":
    unittest.main()
