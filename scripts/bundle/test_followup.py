import os
import unittest
from pathlib import Path

import bundle
import protocol
import test_bundle as support
from unittest import mock
import source_overlay
import prepare_engine

HAS_CANDIDATE = all(os.environ.get(name) for name in (
    "HERMES_CANDIDATE_ENGINE", "HERMES_CANDIDATE_RECEIPT", "HERMES_ENGINE_ROOT"))


class PathCollisionTests(unittest.TestCase):
    def test_rejects_case_folded_payload_destinations(self):
        for paths in (
            ("definitions/A.yaml", "definitions/a.yaml"),
            ("fixtures/example/Article.html", "fixtures/example/article.html"),
            ("fixtures/EXAMPLE/article.html", "fixtures/example/article.html"),
        ):
            with self.subTest(paths=paths), self.assertRaisesRegex(ValueError, "collision"):
                bundle.archive_bytes({paths[0]: b"first", paths[1]: b"second"})


class WireContractTests(support.LocalWork):
    def test_python_rejects_alternate_case_typed_keys(self):
        for data in (b'{"protocol":2,"Protocol":1}', b'{"Protocol":1}',
                     b'{"operations":["unknown.operation"],"Operations":[]}', b'{"Algorithms":[]}'):
            obj = protocol.decode(data)
            with self.assertRaises(ValueError):
                protocol.fields(obj, ("protocol",) if "rotocol" in data.decode() else ("operations", "algorithms"))
        expected = {
            "protocol": 1, "build_id": "1" * 64, "source_revision": "2" * 40,
            "source_sha256": "3" * 64, "executable_sha256": "4" * 64,
            "boundary": "fixture-resolver-v1", "schema": 1,
            "operations": ["content.groups"], "algorithms": [],
        }
        path = self.work / "receipt.json"
        for key in ("protocol", "operations", "algorithms", "build_id"):
            changed = dict(expected)
            changed[key.capitalize()] = changed.pop(key)
            path.write_bytes(protocol.encode(changed))
            with mock.patch.object(bundle, "run", side_effect=AssertionError("must not execute")):
                with self.assertRaises(ValueError):
                    bundle.selected_engine(self.work / "must-not-read-executable", path)
        self.assertEqual(protocol.decode(b'{"Mixed":"one","mixed":"two"}'), {"Mixed": "one", "mixed": "two"})

    def test_adapter_preserves_nytimes_substrings_with_explicit_formats(self):
        spec = {
            "protocol": 1, "definitions": ["definitions/bbc.yaml", "definitions/nytimes.yaml"],
            "operations": ["content.groups", "transform.string.replace"], "algorithms": [],
            "case_sources": [
                {"definition": "definitions/bbc.yaml", "path": "fixtures/bbc/cases.json", "prefix": "bbc",
                 "formats": ["html", "markdown", "text"]},
                {"definition": "definitions/nytimes.yaml", "path": "fixtures/nytimes/cases.json", "prefix": "nytimes",
                 "formats": ["html", "markdown", "text"], "contains_formats": ["html", "markdown"]},
            ],
        }
        path = self.work / "combined.json"
        path.write_bytes(protocol.encode(spec))
        _, files, _ = bundle.collect(support.ROOT, path)
        suite = protocol.decode(files["conformance.json"])
        nyt = [case for case in suite["cases"] if case["definition"] == "definitions/nytimes.yaml"]
        self.assertEqual(len(nyt), 2)
        canonical = protocol.decode((support.ROOT / "fixtures/nytimes/cases.json").read_bytes())
        for case, original in zip(nyt, canonical["cases"]):
            self.assertEqual(case["formats"], ["html", "markdown", "text"])
            self.assertEqual(case["contains"], {"html": original["contains"], "markdown": original["contains"]})
            self.assertEqual(case["exactly_once"], original["exactly_once"])
            self.assertEqual(case["exclude"], original["exclude"])

    def test_formats_and_assertion_types_are_not_coerced(self):
        for value in ([], ["HTML"], ["html", "html"], ["text", "html"], "html", [True]):
            with self.assertRaises(ValueError):
                bundle.formats(value)
        for value in ([True], [""], ["x" * 8193], "fragment"):
            with self.assertRaises(ValueError):
                bundle.assertions(value)


class OverlayProvenanceTests(support.LocalWork):
    def make_overlay(self, name, paths):
        with mock.patch.object(source_overlay, "pinned_revision"):
            manifest = source_overlay.capture(self.work, "a" * 40, name, paths)
        data = protocol.encode(manifest)
        path = self.work / (name + ".json")
        path.write_bytes(data)
        return path, protocol.digest(data)

    def test_separate_pinned_overlays_and_reproducible_capture(self):
        (self.work / "runtime.go").write_bytes(b"runtime source")
        (self.work / "runner.go").write_bytes(b"runner source")
        first = self.make_overlay("runtime34", ["runtime.go"])
        second = self.make_overlay("conformance33", ["runner.go"])
        first_bytes = first[0].read_bytes()
        self.make_overlay("runtime34", ["runtime.go"])
        self.assertEqual(first_bytes, first[0].read_bytes())
        files, provenance = source_overlay.verify(self.work, "a" * 40, [first, second])
        self.assertEqual(set(files), {"runtime.go", "runner.go"})
        self.assertEqual([item["name"] for item in provenance], ["runtime34", "conformance33"])
        self.assertEqual(provenance[0]["manifest_sha256"], first[1])
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            source_overlay.verify(self.work, "a" * 40, [(first[0], "0" * 64)])
        (self.work / "runtime.go").write_bytes(b"changed runtime")
        with self.assertRaisesRegex(ValueError, "changed since capture"):
            source_overlay.verify(self.work, "a" * 40, [first, second])

    def test_concurrent_capture_change_and_conflicting_overlays_fail(self):
        (self.work / "runtime.go").write_bytes(b"runtime")
        first = self.make_overlay("runtime34", ["runtime.go"])
        second = self.make_overlay("conformance33", ["runtime.go"])
        with self.assertRaisesRegex(ValueError, "overlapping"):
            source_overlay.verify(self.work, "a" * 40, [first, second])
        with mock.patch.object(source_overlay, "stable_read",
                               side_effect=[(b"old", (1,)), (b"new", (2,))]):
            with self.assertRaisesRegex(ValueError, "changed during capture"):
                source_overlay.stable_files(self.work, ["runtime.go"])
        with mock.patch.object(prepare_engine, "pinned_revision", side_effect=AssertionError("must fail before build")):
            with self.assertRaisesRegex(ValueError, "cannot be combined"):
                prepare_engine.prepare(self.work, "a" * 40, self.work / "build",
                                       overlay_root=self.work, source_root=self.work, source_manifests=[first])

    def test_overlay_cannot_alias_an_immutable_base_destination(self):
        base = {"internal/validation/url.go": b"resolver := &net.Resolver{}",
                "cmd/definition-conformance/main.go": b"runner",
                "runtime.go": b"immutable base"}
        with mock.patch.object(prepare_engine, "pinned_revision"), \
                mock.patch.object(prepare_engine, "snapshot", return_value=base), \
                mock.patch.object(source_overlay, "verify", return_value=({"Runtime.go": b"overlay"}, [])), \
                mock.patch.object(prepare_engine, "offline_environment", side_effect=AssertionError("reached build setup")):
            with self.assertRaisesRegex(ValueError, "collision"):
                prepare_engine.prepare(self.work, "a" * 40, self.work / "build",
                                       source_root=self.work, source_manifests=[("manifest", "0" * 64)])
        self.assertFalse((self.work / "build").exists(), "collision must fail before copying sources")

    def test_deletion_only_overlay_is_explicit_and_reproducible(self):
        with mock.patch.object(source_overlay, "pinned_revision"), \
                mock.patch.object(source_overlay, "validate_deletions") as validate:
            manifest = source_overlay.capture(self.work, "a" * 40, "cutover46", [], ["legacy.go"])
        self.assertEqual(manifest["files"], [])
        self.assertEqual(manifest["deletions"], ["legacy.go"])
        validate.assert_called_once_with(self.work, "a" * 40, ["legacy.go"])

    def test_deletions_reject_stale_base_and_cross_overlay_conflicts(self):
        deletion = {
            "protocol": 1, "name": "cutover46", "base_revision": "a" * 40,
            "files": [], "deletions": ["legacy.go"],
        }
        deletion_path = self.work / "deletion.json"
        deletion_path.write_bytes(protocol.encode(deletion))
        pin = protocol.digest(deletion_path.read_bytes())
        with mock.patch.object(source_overlay, "base_regular_file"):
            files, provenance = source_overlay.verify(self.work, "a" * 40, [(deletion_path, pin)])
        self.assertEqual(files, {})
        self.assertEqual(provenance[0]["deletions"], ["legacy.go"])

        (self.work / "legacy.go").write_bytes(b"stale replacement")
        with mock.patch.object(source_overlay, "base_regular_file"):
            with self.assertRaisesRegex(ValueError, "remains"):
                source_overlay.verify(self.work, "a" * 40, [(deletion_path, pin)])
        (self.work / "legacy.go").unlink()

        (self.work / "legacy.go").write_bytes(b"overlay addition")
        addition = self.make_overlay("runtime46", ["legacy.go"])
        with mock.patch.object(source_overlay, "base_regular_file"):
            with self.assertRaisesRegex(ValueError, "overlapping"):
                source_overlay.verify(self.work, "a" * 40, [addition, (deletion_path, pin)])

    def test_deletions_require_safe_regular_pinned_base_paths(self):
        with mock.patch.object(source_overlay, "run", return_value=b"120000 blob deadbeef\tlegacy.go\n"):
            with self.assertRaisesRegex(ValueError, "regular"):
                source_overlay.base_regular_file(self.work, "a" * 40, "legacy.go")
        with mock.patch.object(source_overlay, "run", return_value=b""):
            with self.assertRaisesRegex(ValueError, "absent"):
                source_overlay.base_regular_file(self.work, "a" * 40, "legacy.go")

        linked = self.work / "linked"
        linked.symlink_to(self.work, target_is_directory=True)
        with mock.patch.object(source_overlay, "base_regular_file"):
            with self.assertRaisesRegex(ValueError, "linked"):
                source_overlay.validate_deletions(self.work, "a" * 40, ["linked/legacy.go"])

    def test_prepare_applies_deletions_in_memory_only(self):
        base = {
            "internal/validation/url.go": b"resolver := &net.Resolver{}",
            "cmd/definition-conformance/main.go": b"runner",
            "legacy/site_registry.go": b"compiled registry",
            "unrelated/base.go": b"retain me",
        }
        overlays = [{"name": "cutover46", "manifest_sha256": "1" * 64,
                     "files": [], "deletions": ["legacy/site_registry.go"]}]
        with mock.patch.object(prepare_engine, "pinned_revision"), \
                mock.patch.object(prepare_engine, "snapshot", return_value=base), \
                mock.patch.object(source_overlay, "verify", return_value=({}, overlays)), \
                mock.patch.object(prepare_engine, "offline_environment", side_effect=RuntimeError("stop before build")):
            with self.assertRaisesRegex(RuntimeError, "stop before build"):
                prepare_engine.prepare(self.work, "a" * 40, self.work / "build",
                                       source_root=self.work, source_manifests=[("manifest", "0" * 64)])
        source = self.work / "build" / "source"
        self.assertFalse((source / "legacy/site_registry.go").exists())
        self.assertEqual((source / "unrelated/base.go").read_bytes(), b"retain me")


@unittest.skipUnless(HAS_CANDIDATE, "requires explicitly prepared candidate, never fetches")
class ReviewIntegrationTests(support.LocalWork):
    def setUp(self):
        super().setUp()
        self.engine = Path(os.environ["HERMES_CANDIDATE_ENGINE"])
        self.receipt = Path(os.environ["HERMES_CANDIDATE_RECEIPT"])
        prepared = Path(os.environ["HERMES_ENGINE_ROOT"]) / "internal/definitionbundle/testdata/pinned"
        self.manifest = protocol.decode((prepared / "manifest.json").read_bytes())
        import io
        import tarfile
        with tarfile.open(fileobj=io.BytesIO((prepared / "bundle.tar").read_bytes()), mode="r:") as archive:
            self.files = {member.name: archive.extractfile(member).read() for member in archive}

    def check(self, name, files=None, mutate=None):
        files = files or self.files
        archive = bundle.archive_bytes(files)
        manifest = dict(self.manifest)
        manifest["files"] = protocol.file_records(files)
        pin = protocol.digest(archive)
        manifest["archive"] = {"name": f"definitions-{manifest['version']}-{pin}.tar",
                               "size": len(archive), "format": "ustar-v1", "sha256": pin}
        data = protocol.encode(manifest)
        if mutate:
            data = mutate(data)
        manifest_path, archive_path = self.work / (name + ".json"), self.work / (name + ".tar")
        manifest_path.write_bytes(data)
        archive_path.write_bytes(archive)
        return bundle.conformance(self.engine, self.receipt, manifest_path, protocol.digest(data),
                                  archive_path, pin, self.work / (name + "-loaded"))

    def test_real_public_api_cannot_certify_double_dot_generic_fallback(self):
        for index, host in enumerate(("www.example.com", "www.example.com.", "www.example.com..")):
            suite = protocol.decode(self.files["conformance.json"])
            case = suite["cases"][0]
            case["url"] = "https://" + host + "/report"
            case["expect"] = {"url": case["url"]}
            case["exactly_once"], case["exclude"] = [], []
            files = dict(self.files, **{"conformance.json": protocol.encode(suite)})
            report = self.check(f"host{index}", files)
            if host.endswith(".."):
                self.assertFalse(report["passed"], "generic-only URL assertion incorrectly certified this definition")
                self.assertIn("does not select", report["errors"][0])
            else:
                self.assertTrue(report["passed"], report)

    def test_manifest_and_suite_aliases_cannot_reach_real_loader(self):
        for index, mutation in enumerate((
            lambda data: data.replace(b'"protocol":1', b'"protocol":2,"Protocol":1', 1),
            lambda data: data.replace(b'"operations":', b'"operations":["unknown.operation"],"Operations":', 1),
            lambda data: data.replace(b'"algorithms":', b'"Algorithms":', 1),
        )):
            result = self.check(f"alias-manifest{index}", mutate=mutation)
            self.assertFalse(result["passed"], result)
            self.assertEqual(result["cases"], [])
        files = dict(self.files)
        files["conformance.json"] = files["conformance.json"].replace(b'"definition":', b'"Definition":', 1)
        result = self.check("alias-suite", files)
        self.assertFalse(result["passed"], result)
        self.assertEqual(result["cases"], [])


if __name__ == "__main__":
    unittest.main()
