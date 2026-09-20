# Issue 38 cohort B: selector-string-2

This scoped candidate covers the 23 frozen `selector-string-2` inventory identities from
issue 38. It is an unapproved pilot overlay, not a release or production authorization.

## Inventory and definitions

- Frozen inventory source revision: `2cc319bac8ce6d869f64b4268a74ce293cfe336b`.
- Accounted identities: 23, with exact per-site records under `evidence/sites/`.
- Canonical definitions are under `definitions/`; the existing `definitions/bbc.yaml`
  and `fixtures/bbc/` pilot are reused without duplication.
- Synthetic, legally retainable layout reconstructions are under `fixtures/<RegistryID>/`
  alongside `cases.json`; these exact three-component fixture paths are the bundle inputs. They
  do not republish publisher prose or assets.
- `evidence/cohorts/38.json` is the disjoint cohort record; `38-spec.json` binds the
  selected files and test identities. Neither file mints production approval.

## Migration treatment

Effective metadata selectors, ordered content groups, removals, default-cleaner state and
simple tag renames are represented with schema-1 typed YAML. `Format`, `Timezone`, `AllowMultiple`, `Extend` and pagination settings are omitted because
`inventory/settings-audit.md` records their ineffective consumers (or absent consumers).
`Dek`/`Excerpt` are also omitted where they are not public custom outputs; the same audit
explains that they are not read as site-specific custom outputs. The prepared-document `meta` normalization is retained; the Gruene
OpenGraph selector is expressed against the prepared `meta[name]` form.

The E! Online, NPR and Uproxx child/credit renames are ordered before their parent renames,
so both legacy simple-tag operations remain observable under the typed executor.

## Fresh sampling

Bounded public representative-article requests were recorded per identity on 2026-09-19. Discovery used
RSS feeds, headline/card/article anchors, current fixture URL hints and site-appropriate
permalinks; feeds, static assets, navigation, privacy pages and listings were filtered out.
No authentication, botwall/paywall bypass, or crawl was used. Upstream response bodies were
reviewed in memory, parsed with Hermes `ParseHTML` in html/markdown/text, and not retained.
The fresh evaluations use the prepared rich35 `migration-probe` (SHA-256
`09386c379f2dac6d3d68f3827a22f2da330077fdd576859831274ae4901fc717`) with
explicit per-site YAML and caller-supplied captures; the probe performs no HTTP or DNS.
Results:

- 16 `fresh-capture-only`: current article/content pages parsed with substantive title/body
  output and no asserted live selector repair.
- 1 `repaired`: Mental Floss observed `article#main-article` while both frozen content roots
  were absent. Its current-layout synthetic selector regression and current/legacy `ParseHTML`
  comparison retain the before/after proof.
- 6 `current-layout-unverified`: Al.com and Fandom were blocked, Le Monde returned a client
  challenge, ScienceFly returned no article content, Prospect did not expose an independent
  source headline or paragraph baseline, and BroadwayWorld exposed articleBody only through
  JSON-LD fallback with no rendered custom content root.

Fresh parser metrics, source headline observations, first/middle/last
article-paragraph SHA-256/length/presence flags, clutter-observation metadata, HTTP status, final URL
and response hashes are recorded per site. Paragraph mismatches remain explicit gap records; no
publisher paragraph quotations or raw HTML are retained. A fresh result is evidence of bounded
HTML/parser review only; it is not a production compatibility or approval claim.

The correction replaced non-article evidence for Gruene (topic page), Mental Floss (HTTP 410),
BBC (bad URL) and Uproxx (category redirect). Gruene, NY Daily News and Prospect had proposed
selectors removed because their representative-page comparisons did not establish a parser repair.
BBC continues to reuse its existing pilot definition and fixtures without a duplicate host entry.

## Deterministic validation

The candidate uses the prepared engine `bin/issue33-current-candidate-final/definition-conformance`
and receipt, without recompiling the peer-mutated tree. The explicit cohort spec is
`evidence/cohorts/38-spec.json`.

```sh
python3 scripts/bundle/bundle.py prepare \
  --repository . \
  --revision 8a2c997db78011cd41be6cae0fe4334b5a6f4119 \
  --spec evidence/cohorts/38-spec.json \
  --version cohort-b-38-correction \
  --scope pilot \
  --output bin/issue38-cohort-b-correction-bundle \
  --engine ../hermes/bin/issue33-current-candidate-final/definition-conformance \
  --engine-receipt ../hermes/bin/issue33-current-candidate-final/engine.json
```

Result: 141 case/format runs passed (23 definitions, including the reused BBC pilot),
with manifest SHA-256 `c64bdf82cdeb3a95a3c19286e39919bfe637e39ffdf027c03f0a445a946c3758`
and archive SHA-256 `e6d9bf0f86446ede95283e0edeb61ee2e2c486a722209580ee15828b0897c225`.
`scripts/cohorts38review/validate.py` also checks all 23 records’ status evidence and derives
the aggregate counts from those records before the bundle is prepared.
No engine source, shared tooling, inventory, other cohort, publication, commit, push or
issue closure is included in this scope.
