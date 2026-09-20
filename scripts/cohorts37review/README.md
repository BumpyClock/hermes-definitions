# Issue 37 correction evidence

`capture.py` is the historical correction-capture helper. It performs one bounded public request for each previously obtained
article URL. It retains the response only in process memory, strictly decodes
the HTTP/meta-declared charset, and supplies UTF-8 bytes to the supplied local
probe over standard input. Its report stores only hashes, lengths, selector
identities, and Boolean comparisons.

The independent oracle uses an `article`-scoped `h1`, falling back only to a
document `h1` and then `meta[property=og:title]`. It normalizes Unicode to
NFKC and collapses whitespace. Source body evidence comes from a semantic
article root, and named first/middle/last edges are checked by exact normalized
visible-text containment in every rendered format, not by output position or
raw Markdown bytes.

## Final acceptance

Run `python3 scripts/cohorts37review/validate.py` and
`python3 -m unittest discover -s scripts/cohorts37review -p 'test_*.py'`.
The final gate requires 23 unique definitions, six fresh successes, ten repairs,
seven documented access/rendering exceptions, and no unresolved failures.

Where present, `final_acceptance` supersedes earlier correction probes. It binds
the current definition digest, independent source segments and metadata,
all three output formats, and the referenced immutable proof artifact.
Repairs also require a bound legacy/current proof with generic fallback disabled.
Other completed correction records retain their linked capture and named-edge
schema. The aggregate must identify the passing canonical conformance report and
its manifest/archive hashes.

Public-capture artifacts retain their actual probe versions; the aggregate's
latest engine identity describes canonical fixture conformance, not a claim that
every historical capture used that engine. Missing or changed artifacts fail
validation rather than being treated as successful evidence.
