# Authoring and loading local definitions

Only `definitions/` contains loadable site rules. Pass that directory, not this
repository root, to `hermes.LoadDefinitions` or `hermes parse --definitions`.
Fixtures, inventory and schema bookkeeping are not extraction rules.

Load once at application startup, handle the returned error, then supply the
snapshot to `hermes.New(hermes.WithDefinitions(snapshot))`. To activate edited
rules, explicitly load a new snapshot and construct new clients; old clients
continue using their original rules. Local loading has no filesystem watch or
network access. Managed acquisition is a separate explicit engine API/startup
mode; see Hermes `docs/api/managed-definitions.md`. A definitions bundle does not
activate itself.

Schema `1` is the versioned declarative language. The authoritative language and numerical
limits are documented in Hermes `docs/api/definitions.md`, and
`hermes.DefinitionCapabilities()` reports runtime support. The current engine implements
exact/www and explicit wildcard host matching, ordered text/attribute metadata,
combined content groups, removal selectors and `default_cleaner` (default true).
It also implements bounded scalar/DOM transforms, noscript recovery, typed JSON
reads and explicitly named algorithms. Capability names, rather than schema
version alone, determine compatibility. Arbitrary code, date-format/timezone
options and unknown settings are rejected. Metadata operates on Hermes's normalized document:
`meta[property][content]` becomes `meta[name][value]`.

Add one immediate YAML file per site with explicit hosts. Exact host rules cover
the ordinary `www.` counterpart; `*.example.com` does not cover `example.com`.
Keep selectors ordered and preserve fallback alternatives unless independent
current evidence demonstrates that they are obsolete. Add cases under
`fixtures/<site>/cases.json`, including missing metadata, meaningful body/noise
assertions and the affected media/transform behavior. Synthetic fixtures must use
original text, not retained publisher prose.

Add the definition and cases to the owning cohort specification with all three
output formats. Declare every operation/algorithm the YAML uses; the real engine
audits missing declarations even when it supports them. Run the owning cohort
evidence gate, `scripts/qualification/qualify.py`, and full-corpus conformance.
Deliberate inventory additions need explicit reconciliation, not a silent file
sweep. `--write` regenerates derived qualification records, not approvals.

An inaccessible page is a documented `current-layout-unverified` exception,
never a synthetic-fixture success. Keep historical captures separate from active
proofs, bind reviewed proof JSON by digest, and do not put publisher captures or
probe binaries in the repository. The offline regression matrix demonstrates
current engine behavior; it does not rerun historical live captures.

For failures, inspect the conformance report's definition, case and format.
Loader errors are atomic configuration failures; fix invalid YAML or missing
capabilities rather than silently dropping a site. A missing candidate or receipt
is a bootstrap error, not permission to download an unpinned release. A known
historical comparison difference still exits nonzero until explicitly reviewed.
