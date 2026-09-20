"""Normalize selected HTML fragments for content-retention comparisons."""

import re
import unicodedata
from html.parser import HTMLParser


BLOCKS = frozenset(
    "article aside blockquote br caption dd div dl dt fieldset figcaption figure "
    "footer form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section "
    "table tbody td tfoot th thead tr ul".split()
)
NON_TEXT = frozenset(("script", "style", "template"))
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())


class _FragmentText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        if self.ignored:
            if tag not in VOID:
                self.ignored.append(tag)
            return
        if tag in NON_TEXT:
            self.ignored.append(tag)
        elif tag in BLOCKS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.ignored:
            if tag in self.ignored:
                while self.ignored:
                    if self.ignored.pop() == tag:
                        break
            return
        if tag in BLOCKS:
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_data(self, value):
        if not self.ignored:
            self.parts.append(value)


def normalized_fragment_text(fragment):
    """Preserve inline adjacency while separating block and break boundaries.

    The caller must select the article region first and render Markdown to HTML
    before invoking this helper. This does not implement CSS visibility, select
    an article, exclude page chrome, or certify a capture as an article.
    """
    parser = _FragmentText()
    parser.feed(fragment)
    parser.close()
    text = unicodedata.normalize("NFKC", "".join(parser.parts))
    return re.sub(r"\s+", " ", text).strip()
