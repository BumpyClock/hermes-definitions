# Definition bundle and conformance protocol 1

This protocol describes **local candidate artifacts**, not authorization to
publish a release. Canonical YAML, site cases, bundle production and cohort
evidence belong to this repository. Hermes owns the loader, extraction runtime,
candidate runner, archive consumer and synthetic engine tests.

## Manifest

`manifest.json` is UTF-8 JSON, at most 2 MiB. Every field below is required.
Wire keys in typed objects are **exact and case-sensitive** at every nesting
level, before struct decoding. `Protocol`, `Operations`, and similar aliases
are rejected even singly; conflicting canonical/alternate keys cannot replace
requirements. Unknown fields, duplicate keys at any depth, null values, incorrect primitive
types, trailing documents and nesting deeper than 20 are rejected. Integer
fields do not accept strings, floating-point values or booleans.

```json
{
  "protocol": 1,
  "version": "bbc-pilot-1",
  "scope": "pilot",
  "source": {
    "repository": "https://github.com/BumpyClock/hermes-definitions",
    "revision": "<40 lowercase hexadecimal commit characters>",
    "state": "overlay",
    "inputs_sha256": "<64 lowercase hexadecimal characters>"
  },
  "definition_schema": 1,
  "engine": {
    "contract": "hermes-local-definitions-v1",
    "operations": ["content.default_cleaner", "content.groups", "hosts.exact-www"],
    "algorithms": []
  },
  "archive": {
    "name": "definitions-bbc-pilot-1-<archive SHA-256>.tar",
    "format": "ustar-v1",
    "sha256": "<archive SHA-256>",
    "size": 5120
  },
  "files": [
    {"path": "conformance.json", "sha256": "<file SHA-256>", "size": 400}
  ]
}
```

The example shows structure, not a valid complete payload or verified digest.
The payload must include `conformance.json`, at least one loadable definition,
and every referenced fixture.

- `version` is a case-sensitive identifier of 1–96 ASCII letters, digits, dots,
  underscores or hyphens, beginning with a letter/digit. It is not a semantic
  version comparison or an instruction to select GitHub's latest release.
- `scope` is exactly `pilot` or `complete`.
- `source.revision` is an explicitly selected full immutable local Git commit.
  `state` is `pristine` only when every selected input matches that revision;
  otherwise it is `overlay`. The producer records the exact selected input-set
  digest and does not imply that a mixed/dirty checkout is a pristine revision.
- `source.inputs_sha256` hashes the canonical file-record array of the selected
  input bytes, including the bundle spec and original case sources. This is
  provenance, not a claim that the source input list is embedded in the archive.
  Archive and per-entry hashes independently bind all distributed payload bytes.
- `engine.contract` is exactly `hermes-local-definitions-v1`. Both protocol and
  definition schema must be supported, **and every declared operation and named
  algorithm must be supported**. Lists are required, sorted, unique and bounded
  to 128 names each; only algorithms may be empty.
- A capability match, not a minimum engine release number, defines compatibility.
  Exact tested builds are recorded in conformance reports. New unknown
  capabilities fail even when the YAML schema remains `1`.
- The real loader validates all YAML. A separate capability-use audit ensures
  required declarations have not been omitted. It recognizes text/attribute
  metadata, combined groups, removals/default cleaning, exact/www/wildcard hosts,
  and the current scalar operation/condition mappings. Each validated
  `content.transforms` operation key requires `transform.<key>`; each `when`
  condition key requires `condition.<key>`. Exact membership in the selected
  engine's authoritative `DefinitionCapabilities().Capabilities` is mandatory.
  An older schema-1 engine without these capabilities rejects scalar bundles.
  The current named algorithm is `abendblatt.deobfuscate`; supported names come
  from the explicitly selected engine receipt, never from inference.
  Conservatively overdeclaring a supported
  operation is allowed and narrows the compatible engine set.
- `archive.name` must exactly equal `definitions-<version>-<sha256>.tar`.
  `files` is a sorted unique array binding every entry's path, size and digest.
  The manifest itself is pinned by a separate SHA-256 supplied by the caller.

Protocol-1 producers serialize JSON with sorted object keys, ASCII escapes,
no insignificant spaces, and one final newline. Canonical file-record arrays
sort by path; record keys are `path`, `sha256`, `size`. Consumers accept other
valid JSON whitespace but compare the **actual** manifest bytes against its pin.
Version identity changes must be surfaced rather than silently replacing a known
version/digest pair. This tool does not implement a persistent release ledger.

## Archive profile and bounds

The archive is uncompressed USTAR. This avoids decompressor ambiguity and
compressed-size expansion during the bootstrap pipeline.

| Constraint | Protocol-1 bound |
| --- | ---: |
| Archive bytes | 80 MiB |
| Total file payload | 64 MiB |
| One file | 8 MiB, nonempty |
| File entries | 4,096 |
| Archive path bytes | 99 ASCII bytes |
| Conformance cases | 1,024 |
| Assertions per case (`exactly_once` + `exclude`) | 128 |
| Content assertion bytes | 8,192 |

The real YAML loader's stricter limits still apply (including 256 KiB per YAML
file, 16 MiB total YAML and 1,024 definitions).

Only these file paths are admitted:

- `definitions/<name>.yaml` (one complete site per immediate file).
- `fixtures/<site>/<name>.html`.
- `conformance.json`.
- `coverage.json`, only for an approved complete candidate.

Each path component starts with an ASCII letter/digit and contains only letters,
digits, underscores, hyphens and nonempty dot-separated segments. Absolute,
traversing, backslash, hidden, noncanonical, duplicate and overlong paths fail.
All payload destinations must also be unique after ASCII case folding, including
fixture paths and directory components: `definitions/A.yaml` and
`definitions/a.yaml` cannot coexist on any platform. Paths are ASCII-only, so
there is no Unicode-normalization ambiguity. Collision checks precede archive
acceptance and directory creation; YAML files are created exclusively, never
truncating an existing file or following a destination symlink.
Do not put baseline inventory records in `definitions/`.

Entries are lexically ordered regular files, mode `0644`, UID/GID zero, empty
owner/group/link names, Unix mtime zero, and no device IDs, links, directory
entries, GNU/PAX extensions or unsupported files. Every body and zero-padding
region ends on a 512-byte boundary. Exactly two zero blocks terminate the archive;
additional blocks, concatenated archives and trailing data fail. The consumer
checks the pinned digest, envelope sizes, metadata, every file digest and padding
before writing any YAML into a fresh caller-owned directory. Fixtures remain in
memory. No archive contents are executed.

Identical selected bytes and metadata yield identical archive and manifest bytes,
regardless of input traversal order, filesystem timestamps, candidate executable
location or output directory. Engine-specific conformance reports are separate
from the independent definitions artifact.

## Conformance suite and reports

`conformance.json` contains `{"protocol":1,"cases":[...]}`. Each case has:

- Unique stable `id`, `definition` and `fixture` paths and an HTTP(S) article `url`.
- Explicit boolean `synthetic`.
- `expect`: exact string values for supported public fields (`title`, `author`,
  `date_published`, `lead_image_url`, `content`, `url`, `domain`).
- Explicit arrays `exactly_once` and `exclude` for content assertions.
- Optional sorted unique `formats`: any of `html`, `markdown`, `text`; absence
  preserves the original HTML-only behavior.
- Optional `contains`: an object mapping a selected format to a nonempty string
  array. These are substring-presence assertions, not exactly-once checks.
  Format keys are exact (`HTML` is invalid). Assertions for HTML/Markdown do not
  apply to text. Canonical source case arrays are adapted using explicitly
  selected `contains_formats` in the bundle spec; they are never dropped.

Dates use `YYYY-MM-DD`. At least one positive assertion is mandatory for every
selected format. The 128-assertion limit includes all format-scoped substrings.
Every definition and fixture needs a case. The runtime's real matcher must select
the definition named by the case, using the raw parsed `URL.Hostname()` exactly
as the public parser does. One final dot retains runtime behavior; repeated
final dots cannot be normalized twice to obtain a false match. A convenient generic fallback cannot
accidentally certify a wrong host mapping.

The runner returns protocol, exact candidate descriptor, requested manifest and
archive pins, definitions version/scope, overall `passed`,
`production_eligible`, attempted HTTP count, in-memory DNS lookup count, all case
IDs/definition paths/fixture paths/output formats/failures, and envelope/loader errors.
Nonzero exit means failure. All fixture mismatches are reported, not just the
first. Envelope/capability/loader failures stop before parsing. Network lookups
are in-memory fixture resolutions, never real DNS; HTTP attempts are denied and
fail conformance.

## Full-inventory production gate

A passing pilot is still **incomplete** and always has
`production_eligible: false`. Relabeling it `complete` does not bypass this gate.
All 125 migrated definitions now have offline regression cases, but these remain
synthetic cases and include separately documented inaccessible-site dispositions.
**No complete production artifact can be certified from this repository's current
evidence**. Passing the full local migration matrix does not bypass this approval
gate.

`release_gate.py` verifies explicitly supplied, independently reviewed inputs:

1. A frozen inventory digest over `inventory/source.json` and all exact
   `inventory/sites/<active-id>.json` file records. It enforces the reviewed
   `2cc319bac8ce6d869f64b4268a74ce293cfe336b` baseline, all 125 unique active
   identities, and their recorded cohorts. The current digest is
   `4b3fd9c901f80663d15b152080f95c45ac4932c5be4b44452034c61101f42ba0`.
2. An externally approved evidence JSON whose exact digest is supplied by the
   caller. Required fields are `protocol:1`, `approved:true`, nonempty `review`,
   `inventory_sha256`, `payload_sha256`, and sorted `sites`.
3. Each evidence site has exact `id`, `cohort`, unique `definition`, and sorted
   nonempty `cases`. Evidence must account for every inventory member and cohort.
   `payload_sha256` binds the complete proposed bundle file-record array,
   excluding `coverage.json`; changing a definition, fixture or assertion
   invalidates the approval.

The tool **verifies approval inputs, never creates approval or fresh-site
evidence**. A review string and checksum are not independent authentication:
the operator must select the actually approved evidence pin from the review.
Absent approval, do not manufacture `approved:true`.

Its output is a caller-pinned release gate with `approved`,
`inventory_sha256`, `evidence_sha256`, `payload_sha256`, `members` (ID → cohort)
and exact approved `sites`. A complete archive includes `coverage.json` containing
`protocol`, the three digests and the same `sites`.
The runner independently verifies equality with the selected gate, payload
bytes, full membership/cohort/definition/case coverage, non-synthetic cases, and
passing real-engine conformance. It rejects synthetic-only or incomplete evidence.
This is an approval boundary, not automatic live-site validation.

## Issue 36 / publication handoff

The producer exports archive, manifest, explicit pins, and a conformance report;
the candidate executable and receipt are separately selected local test inputs.
No manifest field may contain a command, executable path, shell expression,
credential or download instruction.

An updater must preserve these integrity/path/capability boundaries, distinguish
pilots from complete approved publications, and record selected version/digest.
A matching schema alone is insufficient. Candidate provenance is not a stable
release channel or publisher signature. This issue does not implement discovery,
downloads, cache locking/activation, rollback, stable selection or publication.

Publication needs separate approval after full inventory/cohort evidence and
supported-pair conformance pass. Hermes remains a source-only stable-v1 Go module;
do not publish this candidate executable as an engine binary release asset.

For reproducible validation of the current BBC+NYTimes pair, see
[current-candidate-conformance.md](current-candidate-conformance.md).
