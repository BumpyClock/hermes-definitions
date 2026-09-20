# Issue 45: complex exception cohort

This bounded pilot migrates exactly `MediumExtractor`,
`ApartmentTherapyExtractor`, `WwwNationalgeographicComExtractor`,
`NewsNationalgeographicComExtractor`, `WikipediaExtractor`, `YouTubeExtractor`,
and `AbendblattDeExtractor`. It owns the seven listed YAML files, their
three-component synthetic fixture paths, per-site evidence, and
`evidence/cohorts/45-spec.json`.

The definitions use only the structured41 candidate’s declared capabilities.
Apartment Therapy reads optional `sources[0].src` JSON and replaces only a
wrapper whose source was actually present. National Geographic prepends the
observed one- or two-attribute image branches directly at the content root; it
does not invent a lead-slot element. Wikipedia omits its proven no-op infobox
image transform while preserving the effective caption and infobox renames in a
minimal original-layout fixture. Its full article root deliberately retains
headings, lists, figures, non-infobox tables, captions, and prose; the synthetic
full-structure regression proves those survive while edit, contents, navbox, and
reference-wrapper noise are removed. The final core candidate clears the
transform limits for the measured public article and retains the apparent
missing list under rendered-visible comparison: its source included stylesheet
text that is not browser-visible. The legacy cleaner remains disabled; the
scoped list preserve declaration is harmless but cannot be credited as a
cleaner-regression fix while that cleaner is disabled.
YouTube extracts available metadata and description only: it does not fabricate
a video ID, embed, or description. Abendblatt names the only supported decoder
explicitly; decoded characters remain DOM text and are sanitized as text.

Medium’s tested lazy-thumbnail branch derives an embed URL and replaces the
unsafe iframe with a safe labeled link, retaining its real caption. Missing,
malformed, and non-YouTube optional thumbnails create no media link. Its drop-cap fixture covers the actual
single-span layout; the declarative unwrap cannot express the legacy
single-ASCII-character predicate. Invalid Medium numeric `width` remains a
structured-condition limitation because the runtime correctly rejects malformed
present numeric input rather than silently treating it as a number.

The ID capture accepts the actual YouTube `[A-Za-z0-9_-]+` alphabet. The
hyphen-and-underscore regression proves the old `\w+` capture leaves a valid
source-derived URL unrepresented while the current rule produces the safe link
in HTML, Markdown, and text without accepting punctuation as a partial ID.

`45.json` is fresh evidence only. A passing candidate is a pilot and requires
parent review; it is neither a complete-production approval nor issue closure.
