# Synthetic NYTimes transform pilot

These original, offline fixtures exercise engine issue
[#34](https://github.com/BumpyClock/hermes/issues/34). They are not captured
publisher pages and contain no publisher prose or downloaded images.

Selector and operation provenance: `GetNYTimesExtractor` in
`BumpyClock/hermes/internal/extractors/custom/www_nytimes_com.go` at
`d1db16178411f5a7f3b508047e37a2a216acb709`. That implementation replaces every
literal `{{size}}` in `img.g-lazy` source attributes with `640`; missing
attributes are normal. `definitions/nytimes.yaml` expresses that behavior with
`transform.string.replace`, not a built-in site algorithm.

`lazy-image.html` checks repaired image URLs, the first `<base href>`, metadata,
article boundaries and removal of advertisements. `missing-source.html` checks
optional absence, unchanged ordinary image URLs and promotional removal.
`cases.json` records the independent assertions. URL assertions apply to HTML
and Markdown, not plain text.

From the engine checkout, run the canonical offline gate:

```sh
HERMES_DEFINITIONS_PILOT=../hermes-definitions \
  go test -race . -run TestCanonicalDefinitionsNYTimesOffline -count=1
```

The test validates the actual canonical directory and NYTimes hostname match.
It then remaps only the pilot's declared hostname and expected URL hosts to a
public IP, because the current public API resolves DNS even for `ParseHTML`.
All selectors, transforms and fixture bytes remain canonical. An injected
transport supplies the fixture for `Parse`; both public entry points are checked
in HTML, Markdown and text formats. This gate passed for both pilot cases.

This evidence does not establish compatibility with the current public site.
No live request, access attempt or fresh-site qualification was performed.
Baseline inventory and cohort outcome records remain unchanged.
