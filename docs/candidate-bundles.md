# Preparing independent candidate bundles

For the complete local migration matrix, use
[full-corpus qualification](full-corpus-qualification.md). The recipes below
record earlier pilot milestones and do not replace the final pinned pair.

For **current BBC+NYTimes acceptance**, use
[current-candidate-conformance.md](current-candidate-conformance.md).
The original baseline-only recipe below remains useful as an explicit
pre-transform negative control; it does not certify the current scalar runtime.

The bootstrap pipeline needs **local pinned sources and explicit candidate
artifacts**, not supporting releases in either repository. Ordinary tests never
discover/fetch GitHub releases or live sites.

Requirements: Python 3.11+, Git, the engine's selected Go toolchain and its already
cached dependencies. Candidate preparation sets `GOPROXY=off`, `GOSUMDB=off` and
`GOWORK=off`; missing dependencies/toolchains fail rather than being fetched.
Compiler scratch output stays under the chosen project-local work directory.

## 1. Prepare an optional baseline-only engine candidate

Run from the Hermes engine checkout. This explicit bootstrap example uses the
reviewed issue-32 base plus **only** the two new conformance-owned directories
from the supplied overlay root. It does not copy a parallel agent's runtime
changes or claim the result is a pristine Git revision.

```sh
mkdir -p bin
python3 ../hermes-definitions/scripts/bundle/prepare_engine.py \
  --engine-repo . \
  --revision d1db16178411f5a7f3b508047e37a2a216acb709 \
  --overlay-root . \
  --output bin/definition-candidate
```

The output directory must not already exist. It contains:

- `source/`: isolated pinned source plus the explicit owned overlay and offline
  DNS test shim. The original working tree is unchanged.
- `definition-conformance`: the trusted local candidate executable.
- `engine.json`: exact build ID, source revision/content digest, executable
  SHA-256, boundary version, schema and capability namespaces.
- `provenance.json`: pinned base, exact overlay files/digest, complete prepared
  source digest, excluded non-build links, Go version and build target.

The build ID hashes the canonical provenance **before** its own `build_id` field
is added. The executable embeds that ID and source identity, and reports its own
byte digest. `-trimpath`, `-buildvcs=false` and an empty linker build ID prevent
implicit VCS/working-directory identity substitution. An ordinary `go build`
without preparation refuses conformance.

Once an immutable engine revision contains the runner, omit `--overlay-root`.
Do not omit/change the immutable revision or silently substitute a working
checkout when a selected revision lacks the runner. For an already supplied
candidate build, skip preparation and use its explicit executable and verified
receipt. The receipt is trusted caller configuration, not bundle content.

The injected DNS boundary is documented in Hermes
`docs/development/definition-conformance.md`; production URL validation and
private-network denial remain unchanged.

### Explicit pinned source-overlay deletions

To prepare a cutover candidate that removes compiled engine files, capture the
exact additions and deletions separately. Omission from a directory is never a
deletion instruction.

```sh
printf '[]\n' > bin/cutover-additions.json
printf '["internal/extractors/custom/index.go"]\n' > bin/cutover-deletions.json
python3 ../hermes-definitions/scripts/bundle/source_overlay.py \
  --source-root . --base-revision <40-hex-engine-commit> --name cutover-46 \
  --paths bin/cutover-additions.json --deletions bin/cutover-deletions.json \
  --output bin/cutover-46-overlay.json
```

The selected deletion paths must be safe, sorted unique regular files in the
pinned base revision and must already be absent from the explicitly selected
working source. Pass the printed manifest digest to `prepare_engine.py` with
`--source-root` and `--source-overlay MANIFEST=SHA256`. Preparation applies the
deletions only to its new in-memory prepared-source snapshot; it never deletes
from the working tree. The provenance/build identity records deletion paths, and
the prepared source digest covers the resulting file set, including a
deletion-only overlay.

```sh
python3 ../hermes-definitions/scripts/bundle/prepare_engine.py \
  --engine-repo . --revision <40-hex-engine-commit> \
  --source-root . --source-overlay bin/cutover-46-overlay.json=MANIFEST_SHA256 \
  --output bin/cutover-46-candidate
```

## 2. Prepare the BBC pilot

Still from the engine checkout:

```sh
python3 ../hermes-definitions/scripts/bundle/bundle.py prepare \
  --repository ../hermes-definitions \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec ../hermes-definitions/scripts/bundle/bbc-pilot.json \
  --version bbc-pilot-1 --scope pilot \
  --engine bin/definition-candidate/definition-conformance \
  --engine-receipt bin/definition-candidate/engine.json \
  --output bin/bbc-candidate
```

The spec explicitly selects `definitions/bbc.yaml` and existing canonical
`fixtures/bbc/cases.json` plus its HTML files. It does **not** interpret the
125-site frozen inventory as loadable YAML or automatically sweep in another
agent's pilot.

Preparation produces the content-addressed `.tar`, `manifest.json`, `pins.json`,
`conformance-report.json`, and the validated local `loaded-definitions/`.
Failed conformance is nonzero and preserves the diagnostic report; produced
bytes alone do not mean a candidate passed. Every output directory must be new.

The BBC cases are existing synthetic fixtures, not current-layout evidence.
A passing pilot cannot pass the complete-production gate. See
[bundle-protocol.md](bundle-protocol.md) for exact formats and approved cohort
evidence requirements.

## 3. Consume an explicitly prepared bundle

Copy the reviewed manifest/archive hashes from `pins.json` into the invocation.
Never discover a version or silently use a different engine on failure.

```sh
python3 ../hermes-definitions/scripts/bundle/bundle.py check \
  --engine bin/definition-candidate/definition-conformance \
  --engine-receipt bin/definition-candidate/engine.json \
  --manifest bin/bbc-candidate/manifest.json \
  --manifest-sha256 MANIFEST_SHA256 \
  --archive bin/bbc-candidate/definitions-bbc-pilot-1-ARCHIVE_SHA256.tar \
  --archive-sha256 ARCHIVE_SHA256 \
  --work bin/bbc-consumed
```

The trusted executable is hashed **before execution**, its `-describe` result
must match the supplied receipt, and the runner independently checks both
expected executable digest and build ID. Untrusted bundle metadata cannot choose
an executable or invoke a shell.

Reports identify the actual build/byte digest and bundle version/digests, along
with each failed definition, fixture, case and cause. Matching schema versions
do not suppress missing operation/algorithm errors.

## 4. Offline validation automation / CI

Run producer-only tests without preparing an engine:

```sh
python3 -m unittest discover -s ../hermes-definitions/scripts/bundle \
  -p 'test_*.py' -v
```

Candidate integration tests explicitly skip without their required candidate
inputs. CI that requires cross-repository acceptance must prepare/provide those
inputs first. Use a **current-runtime** candidate from the separate-overlay
recipe, not the baseline negative control above:

```sh
HERMES_CANDIDATE_ENGINE="$PWD/bin/current-candidate/definition-conformance" \
HERMES_CANDIDATE_RECEIPT="$PWD/bin/current-candidate/engine.json" \
HERMES_ENGINE_ROOT="$PWD" \
HERMES_DEFINITIONS_REVISION=8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  python3 -m unittest discover -s ../hermes-definitions/scripts/bundle \
  -p 'test_*.py' -v
```

This runs BBC conformance twice and compares the full independent artifact bytes,
checks the engine-owned prepared synthetic bundle pins, verifies missing/unknown
capability rejection, induces a real fixture mismatch, rejects engine selection
mismatches, and tests the pilot/complete boundary. Current integration also covers
all three output formats for both sites, format-scoped substring failures,
missing transform/condition declarations, exact wire keys and real host binding.
Supply `HERMES_OLD_CANDIDATE_ENGINE` and `HERMES_OLD_CANDIDATE_RECEIPT` explicitly
to exercise pre-transform engine rejection as well. No test downloads a release.

Also exercise real public URL denials in the prepared snapshot:

```sh
(
  cd bin/definition-candidate/source
  TMPDIR="$PWD/../go-work" GOTMPDIR="$PWD/../go-work" \
    GOPROXY=off GOSUMDB=off GOWORK=off \
    go test ./internal/definitionbundle/... ./cmd/definition-conformance -count=1
)
```

No repository release or GitHub Actions dispatch is needed. These scripts are
the offline automation entrypoints; a future CI job can supply reviewed candidate
artifacts or pinned local checkouts using the same commands. This bootstrap
change intentionally does not add a workflow that assumes an unpublished
supporting engine revision or invents a release dependency.

## Ownership and release approval

Canonical BBC files and frozen baseline inventory are unchanged. New engine
fixtures are synthetic protocol tests, not copies of canonical site cases.
Candidate overlay support is confined to `cmd/definition-conformance` and
`internal/definitionbundle`; adding runtime operations belongs to separate
engine work.

Supported-pair evidence is the recorded exact candidate descriptor and report,
not “current stable”, “latest”, or an unqualified Git revision for an overlay
build. Existing stable engine releases are not assumed to support YAML.

Archive/manifest publication, production installation, updater activation and
credentials remain separate approval gates. No candidate executable is a
release asset. The Hermes Go module stays stable-v1 and source-only.

## Historical pre-review staging verification

These historical identities describe the initial BBC-only milestone. They are
**not the final reviewed candidate**; the three review corrections and combined
current-runtime integration are recorded in
[current-candidate-conformance.md](current-candidate-conformance.md).

The following pair was verified locally on 2026-09-13 with Go 1.27.1 on
darwin/arm64. It is a candidate overlay build, **not** the pristine base revision
or a published supported engine release.

| Identity | Value |
| --- | --- |
| Engine base | `d1db16178411f5a7f3b508047e37a2a216acb709` |
| Prepared source SHA-256 | `8f47c4f0b2e4d8c77ef7c1b9d0ab0d1467e625354a75aa475dd38b111a666b15` |
| Candidate build ID | `20b3bcbe5351af65ad2c1f3156ce617d8582f3580458fb2651dbd5a3624b142f` |
| Executable SHA-256 | `6619877f5d8450b851f01c0817bafbb43a37bbf6633f5d5189e7ca95a51b21dc` |
| Definitions base | `8a2c997db78011cd41be6cae0fe4334b5a6f4119` |
| Definitions version / scope | `bbc-pilot-1` / `pilot` |
| BBC manifest SHA-256 | `70236678bc4708e66803c50ecb3ef4f3f310c4a5679b360e9c6aaaf4ea7f7d16` |
| BBC archive SHA-256 | `c815b846aa1c2688a77dd4dba0ed2bbf511bd4e3bc250ee12da9658a84a51137` |

The two BBC cases passed with **zero HTTP attempts**, four in-memory fixture
lookups, no DNS/network fallback, and `production_eligible: false`.
The engine-owned pinned synthetic bundle also passed through this executable.
Identical BBC preparations produced identical archive, manifest, pins and reports.

Actual commands (from the engine checkout unless noted):

```sh
python3 ../hermes-definitions/scripts/bundle/prepare_engine.py \
  --engine-repo . --revision d1db16178411f5a7f3b508047e37a2a216acb709 \
  --overlay-root . --output bin/issue33-candidate-v2

HERMES_CANDIDATE_ENGINE="$PWD/bin/issue33-candidate-v2/definition-conformance" \
HERMES_CANDIDATE_RECEIPT="$PWD/bin/issue33-candidate-v2/engine.json" \
HERMES_ENGINE_ROOT="$PWD" \
HERMES_DEFINITIONS_REVISION=8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  python3 -m unittest discover -s ../hermes-definitions/scripts/bundle \
  -p 'test_*.py' -v

python3 ../hermes-definitions/scripts/bundle/bundle.py prepare \
  --repository ../hermes-definitions \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec ../hermes-definitions/scripts/bundle/bbc-pilot.json \
  --version bbc-pilot-1 --scope pilot \
  --engine bin/issue33-candidate-v2/definition-conformance \
  --engine-receipt bin/issue33-candidate-v2/engine.json \
  --output bin/issue33-bbc-candidate

(
  cd bin/issue33-candidate-v2/source
  TMPDIR="$PWD/../go-work" GOTMPDIR="$PWD/../go-work" \
    GOPROXY=off GOSUMDB=off GOWORK=off \
    go test -race ./internal/definitionbundle/... ./cmd/definition-conformance -count=1
)

TMPDIR="$PWD/bin/issue33-test-work" GOTMPDIR="$PWD/bin/issue33-test-work" \
  GOPROXY=off GOSUMDB=off \
  golangci-lint run ./internal/definitionbundle/... ./cmd/definition-conformance/...
```

Results: all 11 Python tests passed with explicit candidate inputs; all three
owned Go packages passed race tests in the isolated candidate; owned-package
lint reported zero issues. Ordinary Go package tests also passed, with only the
prepared-only network-boundary test skipped; that same test passed in the
prepared snapshot. Producer-only Python tests passed seven tests and explicitly
skipped the four candidate tests without candidate inputs.

Validation caught and corrected a fixture-test assumption (BBC triggers four,
not two, in-memory URL-validation lookups), strict archive padding handling,
initial handling of the two pinned non-build source symlinks, and a misplaced Go
test declaration. Final results above include those corrections.

The persistent local artifacts are under `hermes/bin/issue33-candidate-v2/` and
`hermes/bin/issue33-bbc-candidate/`. They are not release assets. Full shared-tree
`make verify` was not run while the independent scalar-runtime work was active;
validation instead used the isolated exact base plus owned overlay. No live-site
capture, complete production certification, release, tag, workflow dispatch,
commit, push or issue closure was performed.
