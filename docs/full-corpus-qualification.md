# Full-corpus local qualification

This is migration qualification for
[BumpyClock/hermes#47](https://github.com/BumpyClock/hermes/issues/47), not
production-release certification. All 125 frozen identities are accounted for;
the offline matrix contains 229 synthetic cases and 687 HTML/Markdown/text runs.
An offline success is not a new successful publisher capture.

## Dispositions and evidence

| Recorded disposition | Sites | Meaning |
| --- | ---: | --- |
| `fresh-validated` | 44 | Reviewed cohort capture and parser evidence. |
| `fresh-capture-only` | 16 | Cohort 38's original label, retained without promotion; its independent headline/body-retention gate passes. |
| `repaired` | 27 | Reviewed repairs; includes the one `fresh-repaired` complex-cohort outcome. |
| `current-layout-unverified` | 38 | Documented access, rendering or representative-input limitations; not successful current-layout validation. |

`evidence/qualification/matrix.json` maps every frozen ID to its cohort,
definition digest, legacy hosts, disposition and original evidence record.
All seven cohort memberships are exhaustive and disjoint. Cohort 44 has eleven
validated sites and three exceptions; its nine cross-cutting repair sites are
not nine additional outcomes. No current definition identity is outside the
frozen inventory. New host patterns are reconciled separately.

The 38 exceptions are listed by ID in that matrix. Their reasons and bounded
attempts remain in the linked site/cohort records: access denial, unavailable or
changed URLs, missing static article prose, login/JavaScript-only surfaces and
unavailable representative public input. HTTP 200 alone is not acceptance:
YouTube and Abendblatt are explicitly unverified where static responses did not
provide independently identifiable article prose. No access control was bypassed.

The existing cohort 37/38/39/40/43 gates remain active. The full gate also checks
authoritative cohort-40 final proofs, definition hashes, artifact binding,
custom-only paired repairs, all-format paragraph/heading retention, cohort-44
semantic corrections and cohort-45 body assertions. Takagi's explicitly reviewed
CommonMark equivalence permits only the recorded four inserted ASCII spaces,
with source/result hashes and unchanged non-whitespace character order.

`evidence/artifacts/` retains 29 exact hash-addressed proof JSON files plus a
source-path index. Validators never fall back to another checkout's ignored
`bin/` directory. Original historical path strings remain provenance, not
portable executable instructions. Captured publisher HTML, probe binaries and
generated engine checkouts are not committed. Some older live-capture records
retain hashes and summaries only; this qualification does not claim those pages
were recaptured or replayed against the final engine.

## Host coverage and historical compatibility

The prepared host auditor loads the complete directory with the actual engine
loader/matcher. It checks all 161 frozen canonical/declared host strings with
raw, uppercase, final-dot and `www.` variants, then every declared YAML pattern:
810 checks across 125 definitions. It does not infer coverage from case URLs.

The audit exposed a missing Wikipedia apex: `*.wikipedia.org` does not match
`wikipedia.org`. The YAML now explicitly retains both; a negative integration
test removes the apex and requires the audit to fail. Extra host patterns are
BBC `bbc.co.uk`, Blogger `*.blogspot.com`, Huffington Post `huffpost.com`,
Western Journalism `westernjournal.com`/`www.westernjournal.com`, and Wikipedia
`*.wikipedia.org`. Their exact `www.` equivalences are visible in the host report.

The historical comparison uses the unchanged three original synthetic inputs
and frozen `2cc319bac8ce6d869f64b4268a74ce293cfe336b` public-result goldens. It
executes both ParseHTML and Parse, all three formats and custom/generic-IP routes:
36 observations. Eighteen remain byte-equal; eighteen have reviewed differences:

1. Deadspin preserves the formerly missing YouTube media link; content, excerpt,
   FormatMarkdown and word count reflect the repaired media.
2. NPR Markdown separates its image and caption rather than joining them.
   The derived word count changes from 61 to 62.
3. Text output preserves block boundaries; otherwise unchanged routes differ
   only in whitespace and the corresponding FormatMarkdown content.

The original comparator intentionally exits 1, including the explicit
“known gap repaired; review baseline difference” assertion. It does not bless
new goldens or claim byte-for-byte historical equality. The final handoff retains
the complete field-level difference report and exact tested identities.

## Reproduce without a published release

Requirements: Python 3.12+, the engine's Go toolchain and cached dependencies,
and both immutable commits in local Git object stores. No network dependency
installation, tag, release discovery or dirty-tree source capture is used.
Use the definitions source commit and engine revision recorded in the final
handoff. Run from that definitions checkout; output directories must be new.

```sh
python3 scripts/qualification/qualify.py
python3 scripts/baseline/baseline.py validate --engine ../hermes
python3 scripts/baseline/baseline.py evaluate --engine ../hermes
python3 scripts/baseline/baseline.py audit --engine ../hermes

python3 scripts/bundle/prepare_engine.py \
  --engine-repo ../hermes \
  --revision bc6d1866871a50195fb5516eb5188527f3eca59d \
  --output bin/qualification-engine

python3 scripts/bundle/bundle.py prepare \
  --repository . --revision DEFINITIONS_SOURCE_COMMIT \
  --spec evidence/qualification/full-spec.json \
  --version full-corpus-qualification-1 --scope pilot \
  --engine bin/qualification-engine/definition-conformance \
  --engine-receipt bin/qualification-engine/engine.json \
  --output bin/full-corpus

python3 scripts/qualification/historical.py \
  --engine ../hermes \
  --revision bc6d1866871a50195fb5516eb5188527f3eca59d \
  --output bin/historical

HERMES_HOST_AUDIT="$PWD/bin/historical/hosts" \
  python3 -m unittest discover -s scripts/qualification -p 'test_*.py' -v
```

Run baseline `snapshot` once before the baseline commands on a fresh checkout:
`python3 scripts/baseline/baseline.py snapshot --engine ../hermes`.
Do not regenerate inventory or legacy observations during qualification.
Create `bin/` first on a fresh checkout.

Repeat engine preparation in a second new directory and compare `engine.json`
and `provenance.json`. Repeat bundle preparation in a second new directory and
compare archive, manifest, pins and conformance-report bytes. Selected source
inputs must report `pristine`. The source-only engine is built locally; the
candidate binary is a test input, never an engine-release asset.

For the full producer integration suite, explicitly set
`HERMES_CANDIDATE_ENGINE`, `HERMES_CANDIDATE_RECEIPT`, `HERMES_ENGINE_ROOT` and
`HERMES_DEFINITIONS_REVISION` as documented in
[candidate-bundles.md](candidate-bundles.md). Pre-transform rejection additionally
requires the documented historical negative-control executable and receipt;
without them that one test is explicitly skipped.

`historical.py` takes a Git archive of the immutable engine and instruments only
its existing contract-snapshot seam, the documented offline resolver and the
host-audit harness. `provenance.json` records the prepared source digest, harness
digests and executable identities. It never changes either working engine or
frozen baseline. A nonzero historical comparison result is retained for review;
the harness command's success means the comparison was produced, not equivalence.

## Approval boundary and remaining work

The bundle deliberately uses protocol scope `pilot`, which here means
non-production-approved, not “only a subset of definitions.” It contains all 125
rules, but `production_eligible` remains false. The complete-production gate
still requires separately reviewed, pinned full-inventory evidence and
non-synthetic conformance. Issue completion/accepted exceptions cannot
manufacture that approval.

The parent engine handoff owns managed startup/cache behavior, security and
concurrency, released-v1.1.1 API compatibility, resource limits and repeated
benchmarks. This repository owns the corpus, retained proof validation,
historical site baseline, manifest/capability completeness and deterministic
candidate reproduction. Publication, stable-channel selection, pushes, tags,
deployment and production approval remain separate human actions.
