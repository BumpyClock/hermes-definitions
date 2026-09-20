# Issue 44: inline Markdown probes

These minimal original-synthetic probes isolate the inline formatting shape that
was present in the public-capture evidence. They use the immutable rich35
`migration-probe` and the cohort's loaded YAML definitions. Markdown was
rendered with Goldmark 1.7.1 before visible-text comparison.

All four preserve both the Markdown link/emphasis syntax and the expected
visible paragraph text. Their normalized visible-text diff is empty. They do
not reproduce a converter bug, so this cohort does not strip anchors, emphasis,
or other article markup to manufacture raw-string equality.

## Fool

Input fragment:

```html
<div class="article-body"><p>Opening synthetic Fool report.</p><p><a href="/market"><span><strong>Linked synthetic Fool prose.</strong></span></a></p><p>Closing synthetic Fool report.</p></div>
```

Actual Markdown:

```markdown
Opening synthetic Fool report.

[**Linked synthetic Fool prose.**](https://www.fool.com/market)

Closing synthetic Fool report.
```

Rendered visible text:

```text
Opening synthetic Fool report. Linked synthetic Fool prose. Closing synthetic Fool report.
```

## CNET

Input fragment:

```html
<div class="entry-content"><p>Opening synthetic CNET report.</p><p><a href="https://www.cnet.com/related">Linked synthetic CNET prose.</a></p><p>Closing synthetic CNET report.</p></div>
```

Actual Markdown:

```markdown
Opening synthetic CNET report.

[Linked synthetic CNET prose.](https://www.cnet.com/related)

Closing synthetic CNET report.
```

Rendered visible text:

```text
Opening synthetic CNET report. Linked synthetic CNET prose. Closing synthetic CNET report.
```

## Vox

Input fragment:

```html
<div class="duet--article--article-body-component"><p>Opening synthetic Vox report.</p><p><a href="https://www.vox.com/related"><strong>Linked synthetic Vox prose.</strong></a></p><p>Closing synthetic Vox report.</p></div>
```

Actual Markdown:

```markdown
Opening synthetic Vox report.

[**Linked synthetic Vox prose.**](https://www.vox.com/related)

Closing synthetic Vox report.
```

Rendered visible text:

```text
Opening synthetic Vox report. Linked synthetic Vox prose. Closing synthetic Vox report.
```

## Verge

Input fragment:

```html
<div class="duet--article--article-body-component"><p>Opening synthetic Verge report.</p><p><a href="/related"><em>Linked synthetic Verge prose.</em></a></p><p>Closing synthetic Verge report.</p></div>
```

Actual Markdown:

```markdown
Opening synthetic Verge report.

[_Linked synthetic Verge prose._](https://www.theverge.com/related)

Closing synthetic Verge report.
```

Rendered visible text:

```text
Opening synthetic Verge report. Linked synthetic Verge prose. Closing synthetic Verge report.
```
