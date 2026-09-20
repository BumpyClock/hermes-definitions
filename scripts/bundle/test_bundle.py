import copy
import os
import shutil
import tarfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

import bundle
import prepare_engine
import protocol
import release_gate

ROOT = Path(__file__).resolve().parents[2]


class LocalWork(unittest.TestCase):
    def setUp(self):
        self.work = Path.cwd() / (".bundle-test-" + uuid.uuid4().hex)
        self.work.mkdir()

    def tearDown(self):
        shutil.rmtree(self.work)


class ProtocolTests(LocalWork):
    def test_reproducible_archive_order_and_metadata(self):
        files = {"definitions/a.yaml": b"definition", "fixtures/a/article.html": b"article"}
        first = bundle.archive_bytes(files)
        second = bundle.archive_bytes(dict(reversed(list(files.items()))))
        self.assertEqual(first, second)
        self.assertEqual(protocol.digest(first), protocol.digest(second))
        path = self.work / "archive.tar"
        path.write_bytes(first)
        with tarfile.open(path, "r:") as stream:
            self.assertEqual(stream.getnames(), sorted(files))
            for header in stream:
                self.assertEqual((header.uid, header.gid, header.mode, header.mtime), (0, 0, 0o644, 0))
                self.assertTrue(header.isfile())

    def test_rejects_unsafe_inputs_and_bounds(self):
        for name in ("../escape.yaml", "/absolute.yaml", r"definitions\a.yaml", "definitions/.a.yaml"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                bundle.archive_bytes({name: b"x"})
        for payload in (b"", b"x" * (protocol.MAX_FILE + 1)):
            with self.assertRaises(ValueError):
                bundle.archive_bytes({"definitions/a.yaml": payload})
        linked = self.work / "linked"
        target = self.work / "real"
        target.write_bytes(b"file")
        linked.symlink_to(target)
        with self.assertRaises(ValueError):
            protocol.regular_file(linked)
        parent_link = self.work / "parent-link"
        parent_link.symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(ValueError):
            protocol.regular_file(parent_link / "real")

    def test_strict_json_and_capability_types(self):
        for text in (b'{"a":1,"a":2}', b'{"a":null}', b'{"a":NaN}', b'{} {}'):
            with self.assertRaises(ValueError):
                protocol.decode(text)
        for names in (None, "metadata.text", ["b", "a"], ["a", "a"], [True], []):
            with self.assertRaises(ValueError):
                bundle.names(names)
        bundle.names([], allow_empty=True)

    def test_collect_only_explicit_bbc_pilot(self):
        spec, files, _ = bundle.collect(ROOT, ROOT / "scripts/bundle/bbc-pilot.json")
        self.assertEqual([name for name in files if name.startswith("definitions/")], ["definitions/bbc.yaml"])
        suite = protocol.decode(files["conformance.json"])
        self.assertEqual(len(suite["cases"]), 2)
        self.assertTrue(all(case["synthetic"] for case in suite["cases"]))
        self.assertNotIn("inventory/source.json", files)
        self.assertEqual(spec["algorithms"], [])

    def test_no_implicit_engine_selection_or_execution_before_digest(self):
        executable = self.work / "candidate"
        executable.write_bytes(b"not an executable")
        receipt = self.work / "engine.json"
        receipt.write_bytes(protocol.encode({
            "protocol": 1, "build_id": "1" * 64, "source_revision": "2" * 40,
            "source_sha256": "3" * 64, "executable_sha256": "4" * 64,
            "boundary": "fixture-resolver-v1", "schema": 1,
            "operations": ["content.groups"], "algorithms": [],
        }))
        with mock.patch.object(bundle, "run", side_effect=AssertionError("must not execute")):
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                bundle.selected_engine(executable, receipt)
        for revision in ("master", "latest", "v1.0.0", "d1db161"):
            with self.assertRaisesRegex(ValueError, "immutable"):
                protocol.pinned_revision(ROOT, revision)

    def test_candidate_snapshot_has_no_hidden_checkout_substitution(self):
        with mock.patch.object(prepare_engine, "pinned_revision"), mock.patch.object(
                prepare_engine, "snapshot", return_value={"internal/validation/url.go": b"no runner"}):
            with self.assertRaisesRegex(ValueError, "no candidate runner"):
                prepare_engine.prepare(ROOT, "a" * 40, self.work / "output")
        with mock.patch.object(prepare_engine, "pinned_revision"), mock.patch.object(
                prepare_engine, "snapshot", return_value={
                    "internal/validation/url.go": b"changed resolver",
                    "cmd/definition-conformance/main.go": b"runner"}):
            with self.assertRaisesRegex(ValueError, "reviewed DNS seam"):
                prepare_engine.prepare(ROOT, "a" * 40, self.work / "output")

    def test_complete_gate_checks_real_frozen_membership_and_approval_bytes(self):
        inventory_pin, members = release_gate.inventory(ROOT / "inventory")
        self.assertEqual(inventory_pin, "4b3fd9c901f80663d15b152080f95c45ac4932c5be4b44452034c61101f42ba0")
        self.assertEqual(len(members), 125)
        evidence = {"protocol": 1, "approved": True, "review": "synthetic gate unit test, not production approval",
                    "inventory_sha256": inventory_pin, "payload_sha256": "1" * 64,
                    "sites": [{"id": name, "cohort": cohort, "definition": f"definitions/site{i}.yaml",
                               "cases": [f"case{i}"]} for i, (name, cohort) in enumerate(sorted(members.items()))]}
        path = self.work / "evidence.json"
        path.write_bytes(protocol.encode(evidence))
        gate = release_gate.verify(ROOT / "inventory", inventory_pin, path, protocol.digest(path.read_bytes()))
        self.assertEqual(gate["members"], members)
        for change in ("unapproved", "incomplete", "cohort", "duplicate", "changed-pin"):
            changed = copy.deepcopy(evidence)
            if change == "unapproved":
                changed["approved"] = False
            elif change == "incomplete":
                changed["sites"].pop()
            elif change == "cohort":
                changed["sites"][0]["cohort"] = "wrong"
            elif change == "duplicate":
                changed["sites"][1] = changed["sites"][0]
            path.write_bytes(protocol.encode(changed))
            pin = "0" * 64 if change == "changed-pin" else protocol.digest(path.read_bytes())
            with self.subTest(change=change), self.assertRaises(ValueError):
                release_gate.verify(ROOT / "inventory", inventory_pin, path, pin)


@unittest.skipUnless(all(os.environ.get(name) for name in (
    "HERMES_CANDIDATE_ENGINE", "HERMES_CANDIDATE_RECEIPT", "HERMES_ENGINE_ROOT",
    "HERMES_DEFINITIONS_REVISION")), "requires explicit prepared candidate inputs; never fetches or selects latest")
class CandidateIntegrationTests(LocalWork):
    def setUp(self):
        super().setUp()
        self.engine = Path(os.environ["HERMES_CANDIDATE_ENGINE"])
        self.receipt = Path(os.environ["HERMES_CANDIDATE_RECEIPT"])
        self.engine_root = Path(os.environ["HERMES_ENGINE_ROOT"])
        self.revision = os.environ["HERMES_DEFINITIONS_REVISION"]

    def prepare(self, name, spec=None, scope="pilot"):
        return bundle.prepare(ROOT, self.revision, spec or ROOT / "scripts/bundle/bbc-pilot.json",
                              "bbc-pilot-1", scope, self.work / name, self.engine, self.receipt)

    def check(self, manifest, archive, name):
        data = protocol.encode(manifest)
        path = self.work / (name + ".json")
        path.write_bytes(data)
        tar = self.work / (name + ".tar")
        tar.write_bytes(archive)
        return bundle.conformance(self.engine, self.receipt, path, protocol.digest(data), tar,
                                  protocol.digest(archive), self.work / (name + "-loaded"))

    def test_real_bbc_and_full_producer_reproducibility(self):
        first = self.prepare("first")
        second = self.prepare("second")
        self.assertTrue(first["passed"], first)
        self.assertFalse(first["production_eligible"])
        self.assertEqual(len(first["cases"]), 2)
        self.assertEqual(first["http_operations"], 0)
        self.assertGreaterEqual(first["offline_lookups"], len(first["cases"]))
        self.assertEqual(first, second)
        for path in (self.work / "first").iterdir():
            if path.is_file():
                self.assertEqual(path.read_bytes(), (self.work / "second" / path.name).read_bytes())
        self.assertEqual(first["engine"], protocol.decode(self.receipt.read_bytes()))

    def test_prepared_pinned_synthetic_consumption(self):
        prepared = self.engine_root / "internal/definitionbundle/testdata/pinned"
        pins = protocol.decode((prepared / "pins.json").read_bytes())
        result = bundle.conformance(self.engine, self.receipt, prepared / "manifest.json", pins["manifest_sha256"],
                                    prepared / "bundle.tar", pins["archive_sha256"], self.work / "pinned")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["http_operations"], 0)
        self.assertEqual(len(result["cases"]), 1)

    def test_capability_and_fixture_failures_report_exact_pair(self):
        self.prepare("base")
        manifest = protocol.decode((self.work / "base/manifest.json").read_bytes())
        archive = (self.work / "base" / manifest["archive"]["name"]).read_bytes()
        for kind in ("operation", "algorithm", "omitted"):
            changed = copy.deepcopy(manifest)
            if kind == "omitted":
                changed["engine"]["operations"].remove("metadata.text")
            else:
                changed["engine"][kind + "s"].append("unknown." + kind)
                changed["engine"][kind + "s"].sort()
            report = self.check(changed, archive, kind)
            self.assertFalse(report["passed"])
            self.assertEqual(report["definitions_version"], "bbc-pilot-1")
            self.assertEqual(report["engine"], protocol.decode(self.receipt.read_bytes()))
            self.assertIn("operation" if kind != "algorithm" else "algorithm", report["errors"][0])
        _, files, _ = bundle.collect(ROOT, ROOT / "scripts/bundle/bbc-pilot.json")
        suite = protocol.decode(files["conformance.json"])
        suite["cases"][0]["expect"]["title"] = "Deliberately incorrect fixture title"
        files["conformance.json"] = protocol.encode(suite)
        changed_archive = bundle.archive_bytes(files)
        changed = copy.deepcopy(manifest)
        changed["files"] = protocol.file_records(files)
        pin = protocol.digest(changed_archive)
        changed["archive"] = {"name": f"definitions-bbc-pilot-1-{pin}.tar", "sha256": pin,
                              "format": "ustar-v1", "size": len(changed_archive)}
        report = self.check(changed, changed_archive, "fixture-failure")
        self.assertFalse(report["passed"])
        row = next(row for row in report["cases"] if row["failures"])
        self.assertEqual(row["definition"], "definitions/bbc.yaml")
        self.assertTrue(row["fixture"].startswith("fixtures/bbc/"))
        self.assertIn("title", row["failures"][0])
        self.assertEqual(report["http_operations"], 0)

    def test_rejects_complete_pilot_and_mismatched_candidate_selection(self):
        with self.assertRaisesRegex(ValueError, "approved pinned"):
            self.prepare("complete", scope="complete")
        original = protocol.decode(self.receipt.read_bytes())
        changed = dict(original, build_id="0" * 64)
        wrong = self.work / "wrong-engine.json"
        wrong.write_bytes(protocol.encode(changed))
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            bundle.selected_engine(self.engine, wrong)
        self.prepare("pilot")
        manifest = protocol.decode((self.work / "pilot/manifest.json").read_bytes())
        archive = (self.work / "pilot" / manifest["archive"]["name"]).read_bytes()
        manifest["scope"] = "complete"
        report = self.check(manifest, archive, "false-complete")
        self.assertFalse(report["passed"])
        self.assertIn("125 active identities", report["errors"][0])


if __name__ == "__main__":
    unittest.main()
