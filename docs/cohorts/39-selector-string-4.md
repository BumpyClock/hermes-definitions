# Issue 39: declarative cohort D (`selector-string-4`)

This scoped migration owns exactly 23 inventory identities and does not change the Hermes engine. The frozen engine inventory revision is `2cc319bac8ce6d869f64b4268a74ce293cfe336b`; the definitions worktree base is `8a2c997db78011cd41be6cae0fe4334b5a6f4119`.

## Scope

- `ABCNewsExtractor` → `definitions/abcnews.go.com.yaml`; aliases: none; status: `current-layout-unverified`.
- `AppleNewsroomExtractor` → `definitions/www.apple.com.yaml`; aliases: apple.com; status: `fresh-validated`.
- `BloombergExtractor` → `definitions/www.bloomberg.com.yaml`; aliases: none; status: `current-layout-unverified`.
- `BuzzapJpExtractor` → `definitions/buzzap.jp.yaml`; aliases: none; status: `fresh-validated`.
- `ClinicaltrialsGovExtractor` → `definitions/clinicaltrials.gov.yaml`; aliases: none; status: `current-layout-unverified`.
- `GeniusExtractor` → `definitions/genius.com.yaml`; aliases: none; status: `repaired`.
- `GothamistExtractor` → `definitions/gothamist.com.yaml`; aliases: chicagoist.com, laist.com, sfist.com, shanghaiist.com, dcist.com; status: `fresh-validated`.
- `IciRadioCanadaCaExtractor` → `definitions/ici.radio-canada.ca.yaml`; aliases: none; status: `repaired`.
- `JvndbJvnJpExtractor` → `definitions/jvndb.jvn.jp.yaml`; aliases: none; status: `fresh-validated`.
- `LittleThingsExtractor` → `definitions/www.littlethings.com.yaml`; aliases: none; status: `repaired`.
- `MoongiftJpExtractor` → `definitions/www.moongift.jp.yaml`; aliases: none; status: `current-layout-unverified`.
- `OssnewsJpExtractor` → `definitions/www.ossnews.jp.yaml`; aliases: none; status: `current-layout-unverified`.
- `PastebinExtractor` → `definitions/pastebin.com.yaml`; aliases: none; status: `fresh-validated`.
- `PoliticoExtractor` → `definitions/www.politico.com.yaml`; aliases: none; status: `current-layout-unverified`.
- `QdailyExtractor` → `definitions/www.qdaily.com.yaml`; aliases: none; status: `current-layout-unverified`.
- `SBNationExtractor` → `definitions/www.sbnation.com.yaml`; aliases: none; status: `repaired`.
- `SlateExtractor` → `definitions/www.slate.com.yaml`; aliases: none; status: `repaired`.
- `TechCrunchExtractor` → `definitions/techcrunch.com.yaml`; aliases: www.techcrunch.com; status: `fresh-validated`.
- `ThoughtCatalogExtractor` → `definitions/thoughtcatalog.com.yaml`; aliases: none; status: `repaired`.
- `WeeklyAsciiJpExtractor` → `definitions/weekly.ascii.jp.yaml`; aliases: none; status: `fresh-validated`.
- `WwwInfoqComExtractor` → `definitions/www.infoq.com.yaml`; aliases: none; status: `repaired`.
- `WwwPhoronixComExtractor` → `definitions/www.phoronix.com.yaml`; aliases: none; status: `repaired`.
- `YomiuriCoJpExtractor` → `definitions/www.yomiuri.co.jp.yaml`; aliases: none; status: `fresh-validated`.

## Evidence and test design

Each site has a fresh public article attempt in `evidence/sites/`, a synthetic selector-specific offline case under `fixtures/<RegistryID>/`, and a case source that asserts title/content plus applicable metadata and excludes navigation/related markers. Cases and fixtures are the explicit bundle inputs; they contain only minimal synthetic bytes and are not live captures. Live HTML was not retained; evidence records URL, timestamp, status, redirects/errors, SHA-256 and observed title/paragraph/media/noise signals.

Legacy `format`, `timezone`, `allowMultiple`, `Extend`, and pagination settings are not represented in schema 1. They are recorded in the immutable inventory and treated as nonportable/no-op migration inputs; no new semantics were invented. The only retained legacy content transforms are Gothamist element renames and Pastebin element renames, expressed as ordered typed `element.rename` operations.

## Corrected fresh-validation evidence

The original 13 `fresh-validated` records are retained as historical captures, but their
`source_has_first_middle_last` and `parser_has_first_middle_last` booleans are superseded:
field presence is not body retention. The correction is recorded in
`independent_capture_2026_09_19` in each affected site record. It uses one public article
permalink per site, records status, final URL, raw and strict-decoded UTF-8 SHA-256 digests,
and retains no publisher HTML or prose.

Each source headline and body is independently selected from the publisher DOM. Paragraph
evidence is normalized and searched anywhere in the rendered text output, rather than compared
by paragraph index or raw Markdown bytes. Apple Newsroom, JVNDB, and Pastebin use a meaningful
normalized-body-text digest because their publisher content is not paragraph-based. The source
selector and its exclusion rationale are recorded with every capture.

The correction repaired current selectors for Genius, Radio-Canada, LittleThings, SB Nation,
and Thought Catalog. `bin/issue39-cohortD-paired-proof-v2/paired-results.json` is an executable
legacy/current proof, built from the isolated candidate source copy
`bin/issue39-cohortD-paired-proof-v2-source`. It loads the frozen legacy-equivalent YAML and
current YAML separately with `DefinitionsConfigured: true`, `Fallback: false`, and HTML output.
For every repair, the legacy rule returns empty content while the current rule returns both
fixture body markers and excludes navigation/related-noise markers. The proof uses the candidate's
in-memory allowlisted resolver and does not fetch public pages. It proves custom-rule repair on
the synthetic boundary, not that public generic fallback was necessarily broken. No anchors or
emphasis elements were unwrapped.

The aggregate is **8 fresh-validated**, **8 repaired**, and **7
current-layout-unverified**; those counts are derived by
`scripts/cohorts39review/validate.py` from the 23 aggregate statuses. The validator rejects
presence-only claims, independent headline mismatches, a repaired status changed back to fresh,
missing/stale paired-proof artifacts, non-empty legacy output, and enabled generic fallback. It
does not relabel unavailable captures as parser failures.

## Historical date-fixed baseline

The following was the prior date-fixed baseline rather than the correction run:

```sh
cd ../hermes
python3 ../hermes-definitions/scripts/bundle/bundle.py prepare \
  --repository ../hermes-definitions \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec ../hermes-definitions/evidence/cohorts/39-spec.json \
  --version issue39-cohortD-1 --scope pilot \
  --engine bin/issue33-current-candidate-final/definition-conformance \
  --engine-receipt bin/issue33-current-candidate-final/engine.json \
  --output bin/issue39-cohortD-candidate
```

Manifest SHA-256: `def5b15d26139c0bee0c22d45d4550c057a00c9f7725654816a626826acd5661`; archive SHA-256: `3a0045b35840732e62b9cdcd87173f145acb3451f924ec21e1337b0bc6785de2`. Bundle preparation is explicit and offline; no implicit network tests are used.

The prepared rich35 migration probe also evaluated the retained Apple, TechCrunch, Slate, InfoQ, and Phoronix captures in HTML, Markdown, and text. Probe executable SHA-256: `09386c379f2dac6d3d68f3827a22f2da330077fdd576859831274ae4901fc717`; probe JSON SHA-256: `94f380b6712ddf5442c527ca8ad9cff43fa439500b27675e7434d324cc5c9`.

The historical field-presence-only fresh-validation claim is superseded by the corrected evidence
above. Phoronix date capture remains verified under the refreshed candidate. ClinicalTrials
reached a study URL but received only the JavaScript application shell. Slate and InfoQ remain
the preexisting obtained-layout clutter repairs.

## Obtained-layout clutter repairs

Slate now selects the obtained `.article__content` layout and removes its actual CTA, recirculation, ad, share, gift, roadblock, and newsletter wrappers. InfoQ removes the obtained related-sponsor, author-bio, and newsletter wrappers from `div.article__data`. Each repair records before/after parser-output hashes and marker absence in its site evidence; the same markers are excluded in minimized synthetic fixtures.

## Bounded live discovery

For the historical captures, discovery used homepage anchor/card text, dated or permalink-shaped
paths, and content-shape scoring. Feed, API, asset, social, privacy, navigation, font, manifest,
and pagination links were rejected before fetch; no broad crawl was performed.

## ClinicalTrials date disposition

The frozen structural case proves this was already nonfunctional: cascadia rejects `div:has(> span.term[data-term="Last Update Posted"])` with `expected identifier, found > instead`, goquery returns zero matches, and the legacy `customFieldValue` path therefore produces an empty date and absent `DatePublished`. The migration omits that unsupported selector to preserve observed behavior; it does not introduce a new metadata-runtime blocker or arbitrary regex semantics. A supported structural selector was tested as a one-node equivalence on the synthetic shape, but its inline label/date text still yields no date and no date assertion is claimed. The current public study URL remains JS-only and current-layout-unverified.


Legacy-option omissions rely on the frozen consumer audit, not loader capability alone: `inventory/settings-audit.md` records the `.First()`/first-nonempty scalar behavior, no reads of `Format`/timezone, no `Extend` consumer, no active pagination consumer, and the isolated differential probe showing unchanged results when those settings are varied. Per-site evidence repeats these references.

Phoronix date capture is now verified: the date-fixed candidate returns `2026-09-17` from the obtained day-first source in HTML, Markdown, and text, and the synthetic current/historical regressions return `2026-09-17` and `2019-06-01`. The current sample and `internal/fixtures/www.phoronix.com.html` both use `article.full > div.author`, with an author link followed by plain trailing date text; neither has `<time>`, datetime attributes, `meta[property="article:published_time"]`, or JSON-LD `datePublished`. No arbitrary regex or engine change was introduced.

Encoding audit: every retained cohort-D capture used by fresh/repair probes was declared UTF-8 or strictly valid UTF-8. The original raw SHA-256 and decoded probe-input SHA-256 are recorded per site; they are identical, with no transcoding or replacement errors. No non-UTF-8 capture was blanket-decoded or classified as parser loss.

The Phoronix synthetic regressions preserve the actual day-first source shape (`19 September 2026`, `17 September 2026`, `1 June 2019`) while retaining ISO expected results. The refreshed date-fixed candidate proves all three date forms and the retained article body/noise behavior across formats.

The independently re-run correction bundle is
`bin/issue39-cohortD-correction-3-bundle`; it is a pilot overlay, not a release approval.
It passed 87/87 case-format runs with manifest SHA-256
`52d11f863ee82472ea60eda103c0a3ec4dccdf96130b99d12766b9bcc38acd3c`
and archive SHA-256
`605b478bbdb5d83d13754d3c28714924ce7799d710c00b48923bf1cbff342d0a`.
The original engine-side report remains at
`../hermes/bin/issue39-parent-verified/conformance-report.json`, whose archive digest is
`1416988cd1fa6ec6e3f87a6ce580785690e637442b4223def3976d51dd58b51e`.
Cohort 39 remains issue-open and makes no release or publication claim.
