# Current BBC + NYTimes candidate conformance

Historical issue-33 milestone. The complete migration candidate and current
reproduction procedure are in [full-corpus qualification](full-corpus-qualification.md).

This is the completed issue-33 integration with the reviewed scalar runtime.
It supersedes the BBC-only pre-review staging evidence. The candidate exercises
both sites through real `LoadDefinitions` / `WithDefinitions` / `ParseHTML` in
HTML, Markdown and text: **four canonical cases, twelve passing case/format
runs**, zero HTTP attempts, and 24 in-memory lookups with no network-DNS fallback.

The two NYTimes `contains` arrays are preserved as substring assertions for
HTML and Markdown, explicitly selected by `scripts/bundle/current-pilot.json`.
They do not incorrectly assert URL fragments in text. Existing `exactly_once`
and `exclude` assertions remain active in every selected format.
Canonical NYTimes/BBC content and runtime source were not edited by this work.

## Separate source-overlay preparation

The engine source base remains
`d1db16178411f5a7f3b508047e37a2a216acb709`; no commit was created just to build.
The candidate includes two independently named, pinned overlays:

| Overlay | Selected files | Manifest SHA-256 |
| --- | ---: | --- |
| `runtime34` | 18 | `ee37446d94005cddee843a4b1cab700bfb2c11b68aa7d1350e3c7106e97e0e88` |
| `conformance33` | 16 | `330747c10f488bbd6c419bd5af43965eade6b514706cee4e395e22c99f0f5490` |

The runtime overlay contains exactly these reviewed source/test paths:

```text
definitions.go
definitions_nytimes_pilot_test.go
definitions_test.go
definitions_transform_boundaries_test.go
definitions_transform_cleaning_test.go
definitions_transform_errors_test.go
definitions_transform_url_test.go
definitions_transforms_test.go
internal/definitions/definitions.go
internal/definitions/transform_conditions.go
internal/definitions/transform_operations.go
internal/definitions/transform_program.go
internal/definitions/transform_validation.go
internal/definitions/transform_validation_test.go
internal/extractors/custom/extractor_interface.go
internal/parser/error_utils.go
internal/parser/extract_all_fields.go
internal/parser/ordered_content.go
```

The conformance overlay contains the two files in `cmd/definition-conformance`,
the six core Go files plus `review_test.go` and `scalar_test.go` in
`internal/definitionbundle`, the resolver and resolver test in its `offline`
subpackage, and the four existing synthetic preparation/pinned files under its
`testdata`. Each exact path, size and content SHA-256 is in the overlay manifest.
No unrelated working-tree files, runtime documentation or scratch output is
implicitly copied.

For a new capture, supply reviewed, sorted JSON path arrays to the capture tool.
The recorded arrays/manifests are in the engine's ignored
`bin/issue33-overlay-inputs/`. Do not silently add all dirty files to a list.
Current working-tree changes can be inspected with `git diff --name-only` plus
the explicitly owned new paths; selection and capture remain separate.

```sh
python3 ../hermes-definitions/scripts/bundle/source_overlay.py \
  --source-root . --base-revision d1db16178411f5a7f3b508047e37a2a216acb709 \
  --name runtime34 --paths bin/issue33-overlay-inputs/runtime34-paths.json \
  --output bin/issue33-overlay-inputs/runtime34.json

python3 ../hermes-definitions/scripts/bundle/source_overlay.py \
  --source-root . --base-revision d1db16178411f5a7f3b508047e37a2a216acb709 \
  --name conformance33 --paths bin/issue33-overlay-inputs/conformance33-paths.json \
  --output bin/issue33-overlay-inputs/conformance33-v2.json
```

Output manifest files must not exist. Capture checks file identity and bytes
twice; a change during capture fails with an explicit retry requirement.
The manifest schema is exactly `{protocol:1,name,base_revision,files}`, where
`files` is the sorted array of `{path,size,sha256}` records. Each source path is
relative, bounded and ASCII; links and case-folded aliases are rejected.

Preparation accepts these manifests only as **explicit trusted caller inputs**:

```sh
python3 ../hermes-definitions/scripts/bundle/prepare_engine.py \
  --engine-repo . --revision d1db16178411f5a7f3b508047e37a2a216acb709 \
  --source-root . \
  --source-overlay bin/issue33-overlay-inputs/runtime34.json=ee37446d94005cddee843a4b1cab700bfb2c11b68aa7d1350e3c7106e97e0e88 \
  --source-overlay bin/issue33-overlay-inputs/conformance33-v2.json=330747c10f488bbd6c419bd5af43965eade6b514706cee4e395e22c99f0f5490 \
  --output bin/issue33-current-candidate-final
```

The output directory must be new. The builder verifies manifest pins, exact
base revision, all file sizes/digests, disjoint overlay paths, case-folded
destination uniqueness including the immutable base, and stable source
reads before copying/building. Changes since capture fail rather than silently
recapturing. Copies use the verified in-memory bytes. The original narrow
`--overlay-root` cannot be combined with this explicit mode.

`provenance.json` records the exact source overlays, complete prepared-source
digest, builder-source digests, Go version/target and boundary identity.
`engine.json` binds the build ID and executable SHA-256. This is an
**overlay candidate**, not the pristine base revision or a published release.
Preparing the same overlays again in `bin/issue33-current-candidate-final-repeat`
produced the identical source digest, build ID and executable bytes.

## Prepared bundle and recorded identities

```sh
python3 ../hermes-definitions/scripts/bundle/bundle.py prepare \
  --repository ../hermes-definitions \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec ../hermes-definitions/scripts/bundle/current-pilot.json \
  --version current-pilot-1 --scope pilot \
  --engine bin/issue33-current-candidate-final/definition-conformance \
  --engine-receipt bin/issue33-current-candidate-final/engine.json \
  --output bin/issue33-current-pilot-final
```

| Identity | SHA-256 / ID |
| --- | --- |
| Prepared engine source | `383e085bbd87471b295fdb47b9fe1996be88f4548165ee994394e61e004143a2` |
| Engine build ID | `f727851a7ca4123d73ce939f2830f2d9b35f8a8cc2293a94b6547b4b8d4f03b2` |
| Engine executable | `9245d570c9396867228f4e68e5f54c6e3e58610f947fa2027b683c40ada6d91c` |
| Combined manifest | `ff891e6c912ca1660d49557c44ded1f0929559761f8cab0e95cff02a7f29556c` |
| Combined archive | `266a2e8d3b02a817ca5194bb3227a06fe941a293a56d310ae1b7588eeeae39ca` |

The definitions base is explicit and its selected inputs are labeled `overlay`.
No definition source identity is presented as pristine when the selected
NYTimes/spec files differ from that base. Reports and manifests are separate;
repeated bundle preparation yields byte-identical archives, manifests and reports.
The complete report, pins, archive and manifest remain in the ignored output
directory rather than being copied into documentation.

## Review corrections and regression evidence

All three reported bugs were reproduced before correction:

1. Case-folded definition/fixture paths were accepted by both producer and
   consumer. Go and Python now reject every destination collision before
   extraction, and Go uses exclusive file creation. Portable tests cover file
   and directory-component aliases; the local filesystem was observed to be
   case-insensitive. Existing files and a symlink-target sentinel stayed intact.
2. A double-final-dot URL passed the audit and certified a generic URL-only
   result through the real runner. The audit now passes raw `URL.Hostname()` to
   the real matcher. Public conformance tests reject the double dot and preserve
   ordinary/one-final-dot behavior.
3. `Protocol` and nested `Operations` aliases could replace canonical JSON
   values before real loading. Type-aware exact-key validation now precedes Go
   struct decoding. Actual runner tests reject manifest/suite aliases; Python
   rejects the paired typed contracts and malformed receipts. Truly free-form
   map keys remain case-sensitive and are not globally lowercased.

Scalar auditing derives all ten currently implemented `transform.<operation>`
and four `condition.<kind>` requirements from real-loader-validated YAML.
Missing declarations fail even if the engine supports them. Tests add a
condition to an in-memory NYTimes copy, verify its declared success, and reject
its omission; no canonical YAML is rewritten. A deliberately broken URL
substring produces contextual failures in HTML/Markdown, not text.

The explicit pre-transform negative-control executable is
`bin/issue33-review-fixed-baseline/definition-conformance`, with its own receipt.
It rejects the current scalar bundle despite matching schema 1. No named
algorithm or later operation family has been added.

## Exact validation

Run from the engine checkout with cached Go dependencies/toolchain:

```sh
HERMES_CANDIDATE_ENGINE="$PWD/bin/issue33-current-candidate-final/definition-conformance" \
HERMES_CANDIDATE_RECEIPT="$PWD/bin/issue33-current-candidate-final/engine.json" \
HERMES_ENGINE_ROOT="$PWD" \
HERMES_DEFINITIONS_REVISION=8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
HERMES_OLD_CANDIDATE_ENGINE="$PWD/bin/issue33-review-fixed-baseline/definition-conformance" \
HERMES_OLD_CANDIDATE_RECEIPT="$PWD/bin/issue33-review-fixed-baseline/engine.json" \
  python3 -m unittest discover -s ../hermes-definitions/scripts/bundle -p 'test_*.py' -v

(
  cd bin/issue33-current-candidate-final/source
  TMPDIR="$PWD/../go-work" GOTMPDIR="$PWD/../go-work" \
    GOPROXY=off GOSUMDB=off GOWORK=off \
    go test -race ./internal/definitionbundle/... ./cmd/definition-conformance -count=1
  TMPDIR="$PWD/../go-work" GOTMPDIR="$PWD/../go-work" \
    GOPROXY=off GOSUMDB=off GOWORK=off \
    golangci-lint run ./internal/definitionbundle/... ./cmd/definition-conformance/...
)

(
  HERMES_DEFINITIONS_PILOT="$PWD/../hermes-definitions"
  export HERMES_DEFINITIONS_PILOT
  cd bin/issue33-current-candidate-final/source
  TMPDIR="$PWD/../go-work" GOTMPDIR="$PWD/../go-work" \
    GOPROXY=off GOSUMDB=off GOWORK=off \
    go test -race ./ -run 'TestDefinitionsURLBuildPreservesEscapedSegments|TestCanonicalDefinitionsNYTimesOffline' -count=1
)
```

On 2026-09-13, Go 1.27.1/darwin-arm64:

- **24 Python tests passed**, with all explicit candidate inputs and no skips.
- Owned Go packages passed race tests; the prepared-only public SSRF denial
  test ran successfully. The ordinary-build refusal test appropriately skips
  in a prepared binary and passes in ordinary package tests.
- Scoped lint reported **zero issues**.
- Captured-runtime encoded-URL and both-entry-point NYTimes race gates passed.
- The canonical combined report passed **12/12** case/format runs.
- Repeated builds and bundle preparations reproduced their bytes and identities.

No release discovery, real HTTP/DNS, remote updater, commit, tag, publication or
issue closure was performed. Ordinary tests do not fetch candidate artifacts;
integration tests require explicitly prepared inputs. Full shared-tree
`make verify` was not repeated during this follow-up; the focused isolated
checks above cover the reviewed boundaries and current integration.

This remains a **pilot**, with `production_eligible: false`. Full-inventory
production approval, publisher trust and cache/updater work retain their
separate gates; see [bundle-protocol.md](bundle-protocol.md).
