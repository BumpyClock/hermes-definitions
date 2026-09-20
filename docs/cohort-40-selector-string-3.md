# Issue 40: selector-string-3 cohort C

This pilot covers exactly 23 frozen inventory members at engine revision `2cc319bac8ce6d869f64b4268a74ce293cfe336b`.

Definitions are in `definitions/<canonical-domain>.yaml`. Producer-schema synthetic cases are in `fixtures/<RegistryID>/cases.json`. Fresh transport/layout evidence is isolated under `evidence/sites/`; cohort coverage and the candidate spec are `evidence/cohorts/40.json` and `40-spec.json`.

The current loader supports the four effective metadata fields, content groups/removals/default-cleaner control, and ordered simple tag renames. Non-empty legacy `Dek`, `Excerpt`, `Extend`, pagination, format, timezone, and multiplicity settings are recorded with the frozen consumer audit: the custom path does not consume `Dek`/`Excerpt`, `Extend` has no current consumer or public result field, and generic extraction supplies the current `Dek`/`Excerpt` behavior. No site-specific behavior is silently certified.

Fresh article probes use known fixture permalink hints or article URLs and are evaluated through the real Hermes parser. The evidence records independent source-versus-output metadata/body/noise comparisons using hashes and bounded flags without retaining publisher HTML or publisher prose. Seventeen sites are fresh-validated; six remain current-layout-unverified after article-specific blocked, login-only, timeout, or homepage-only attempts. Eight selector additions across seven sites retain the frozen selectors as fallbacks and each has a dedicated synthetic fallback regression.
