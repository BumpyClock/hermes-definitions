# Issue 37 cohort A: `selector-string-1`

This pilot covers exactly the 23 frozen inventory identities assigned to issue 37. It is not a production definition release or approval.

## Scope and migration

Canonical definitions are in `definitions/`; synthetic, legally retainable selector-layout cases are in `fixtures/<RegistryID>/`. Every case source records the frozen source commit and extractor path. The explicit bundle input list is `evidence/cohorts/37-spec.json`, and per-site live attempts and parser observations are isolated in `evidence/sites/`.

The migration preserves ordered metadata alternatives, ordered content groups, removal selectors, default-cleaner state, and simple string/tag renames as typed `element.rename` operations. `Format`, `Timezone`, `AllowMultiple`, `Extend`, and pagination settings remain in the frozen inventory but are omitted from YAML because `inventory/settings-audit.md` documents their ineffective consumers: custom extraction always takes the first selector, never reads field format/timezone members, never emits `Extend`, and never consumes pagination. `Dek` and `Excerpt` are assessed but omitted where the legacy custom path does not publish them.

## Corrected current-site evidence

The original positional paragraph evidence is superseded. The correction made one
bounded direct request to each of the 18 previously obtained public article URLs
on 2026-09-19 UTC; AOL and Rock Paper Shotgun were rechecked after tightening
their canonical-title and Markdown-visible-text normalization. It did not fetch
assets, feeds, index pages, page two, or authenticated/paywalled content, and it
did not bypass botwalls. Raw response bytes and decoded publisher prose existed
only in process memory. The persistent report records only URL, status, byte
count, SHA-256, charset provenance, selectors, lengths, and comparison flags.

The independent headline oracle is an article-scoped `h1`, with an `og:title`
fallback only when no article heading is available. AOL uses its canonical
`og:title`, rather than its syndicated body heading. Unicode is normalized to
NFKC and whitespace is collapsed. The source body is a semantic article root;
caption/deck exclusions are recorded with their actual selector and reason.
Each named first/middle/last source edge is compared by exact normalized visible
text containment in HTML, Markdown, and text output. It is not matched by
paragraph position, tag identity, raw Markdown bytes, or a presence-only flag.

The corrected disposition is **2 fresh-validated**, **1 repaired**, **15
failed-current-layout**, and **5 current-layout-unverified**. AOL and Mashable
are fresh: the core-final Markdown probe retained every independently observed
Mashable source segment in every format. The 15 successful
HTTP captures that remain failures are not relabeled unavailable:
relabeled unavailable: their independent headline/body proof is missing or has
an identified format/body-edge gap. DMagazine (403), MSN (JS shell), People
(403), Reuters (401), and Spektrum (403) remain the bounded unverified
exceptions.

Rock Paper Shotgun is repaired narrowly for prepared-meta lead-image handling
and current in-article clutter removal. Its YAML's
`meta[name="og:image"]`/`value` alternative is proven against the frozen
property/content-only rule with generic fallback disabled in all three formats.
The current-layout fixture places `.advert_container`,
`.leaderboard_container`, `.comments__link`, `.metadata`, `button`, and
`.comments-bubble` inside the article root and verifies their removal while
retaining headings, lists, links, media/captions, and table text. The current
source proof records the observed source selector presence and tests only
nonempty marker text for absence; it does not pretend an empty server-rendered
container is content proof.

The correction capture report is
`../hermes/bin/issue37-cohortA-correction/capture-report-v2.json`
(`e6d9d23d68ea6d1e24c4cc48078cd7c3c33ee7f5fa5b6965652bb7d0baca5d10`).
The probe is
`../hermes/bin/full-transition-structured41-probe/migration-probe`
with SHA-256
`e64c98838ebfde3e9be59de048eec7e41f19e46406b3e097d3ded964ebb179ac`.
All successful corrected captures strictly decoded their HTTP/meta-declared
charset before UTF-8 probe input; no replacement decoding or raw publisher
HTML is committed.

## Offline conformance

The corrected scoped candidate uses
`../hermes/bin/full-transition-corefinal-candidate/definition-conformance`
and `engine.json` (build
`47360ef99a27254df7d24f9733e66dad76207717577716ec60e2c6dfbf35e4e4`).
The explicit command was:

```sh
cd ../hermes-definitions
python3 scripts/bundle/bundle.py prepare \
  --repository . \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec evidence/cohorts/37-spec.json \
  --version cohort37-corefinal \
  --scope pilot \
  --engine ../hermes/bin/full-transition-corefinal-candidate/definition-conformance \
  --engine-receipt ../hermes/bin/full-transition-corefinal-candidate/engine.json \
  --output ../hermes/bin/issue37-cohortA-corefinal-candidate-v1
```

Result: **156/156 HTML, Markdown, and text case/format runs passed**, with zero
HTTP operations and 294 in-memory fixture lookups. Manifest SHA-256:
`f734ecb2a75ff536648f1d7d81325ed91766f46d74cbdf42a777ad1c79a88ae1`;
archive SHA-256:
`2b6e6fca5d1b2da2f914bed723f61740146c2fe3d5066d18e0baa934588e151d`.
The candidate reports `production_eligible: false` and no production approval is
created.

## Scoped correction validator

The correction validator is offline and recomputes the aggregate from the
immutable 23-definition spec, per-site statuses, pinned capture reports, and
the RPS no-fallback artifact:

```sh
python3 scripts/cohorts37review/validate.py
python3 -m unittest scripts/cohorts37review/test_validate.py -v
```

Its negative cases reject a headline comparison flag that conflicts with its
digests and a source proof that omits a named body edge. It also rejects stale
artifact hashes, non-strict decoding, source/result metadata flags that do not
compute, missing rendered formats, presence-only claims, generic fallback in
the RPS repair proof, and counts/gap lists that do not derive from site records.

No Hermes engine source, frozen inventory, existing BBC/NYTimes files, shared bundle scripts, shared baseline, root docs, commit, push, release, or issue closure is part of this cohort work.
