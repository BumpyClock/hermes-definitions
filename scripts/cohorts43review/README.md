# Cohort 43 evidence validation

Run from the definitions repository:

```sh
python3 scripts/cohorts43review/validate.py
python3 -m unittest discover -s scripts/cohorts43review -p 'test_*.py'
```

The validator reads evidence only. It does not fetch pages, generate approval, or
rewrite expected results. Its output identifies the exact checked JSON digest.
It checks that captures and metadata proofs have the same identities, source and
result comparisons are internally consistent, and each body edge is explicitly
named `first`, `middle`, or `last`.

Each edge carries the normalized source-text SHA-256 and a boolean indicating
whether that source text was retained in the rendered article output. The
metadata proof separately records the normalized rendered-body digest. A false
edge requires an independently reviewed `intentional-non-article-removal`
exception with the source selector and rationale; missing article prose is not
an exception. Absent source metadata is explicit rather than inferred.

These checks enforce evidence consistency, not publisher authenticity. Source
selection, normalization, and any removal rationale still require review against
the captured page or its recorded, bounded observations.
