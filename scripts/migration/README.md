# Shared retention normalization

`text_evidence.normalized_fragment_text` compares selected source HTML with
rendered output HTML using one explicit text-normalization rule. Render Markdown
to HTML first. The helper preserves adjacent inline text, inserts separators for
block boundaries and line breaks, decodes HTML entities once, then applies Unicode
NFKC and whitespace normalization.

It is not an article selector or browser/CSS renderer. The caller must establish
the actual article region and independently identify non-article captions,
promotion, navigation, or metadata. Applying it to an entire page does not prove
article retention. Exact structure, hyperlinks, media, and no-break spacing require
their own assertions; this helper only compares normalized text.

```sh
python3 -m unittest discover -s scripts/migration -p 'test_*.py'
```

Do not compare raw Markdown to source text, insert spaces around every inline
element, or treat paragraph positions as stable after legitimate restructuring.
Record the source and output hashes and the normalization used, not publisher
prose.
