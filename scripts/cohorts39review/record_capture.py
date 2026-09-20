#!/usr/bin/env python3
"""Capture derived Issue 39 evidence without retaining publisher HTML."""

from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT.parent / "hermes" / "bin/full-transition-date-probe/migration-probe"
SCOPED_DEFINITIONS = ROOT / "bin/issue39-cohortD-correction-2/definitions"
USER_AGENT = "Mozilla/5.0 (compatible; Hermes-definition-review/1.0)"

SOURCES = {
    "AppleNewsroomExtractor": {
        "headline": "h1.hero-headline",
        "body": ".pagebody",
        "mode": "body",
        "reason": "The Newsroom article pagebody is the publisher's prose container; navigation, press contacts, and legal asides are outside it.",
    },
    "BuzzapJpExtractor": {
        "headline": "h1.entry-title",
        "body": "div.ctiframe",
        "mode": "paragraphs",
        "reason": "ctiframe contains the published post paragraphs; navigation and WordPress widgets are siblings.",
    },
    "GeniusExtractor": {
        "headline": "h1.article_title",
        "body": ".article_rich_text_formatting",
        "mode": "paragraphs",
        "reason": "article_rich_text_formatting is the current story prose block, excluding the site shell and footer lyrics promotion.",
    },
    "GothamistExtractor": {
        "headline": "h1",
        "body": ".article-body",
        "mode": "paragraphs",
        "reason": "article-body contains publisher article paragraphs; gallery and navigation are excluded structurally.",
    },
    "IciRadioCanadaCaExtractor": {
        "headline": "h1",
        "body": "article",
        "mode": "paragraphs",
        "reason": "The public RCI article element contains the report; sibling newsletter and footer sections are excluded.",
    },
    "JvndbJvnJpExtractor": {
        "headline": "title",
        "body": "#news-list",
        "mode": "body",
        "reason": "JVNDB publishes advisory prose as structured non-paragraph text in #news-list.",
    },
    "LittleThingsExtractor": {
        "headline": "h1.entry-title",
        "body": ".entry-content",
        "mode": "paragraphs",
        "reason": "entry-content is the current post's prose block; subscription and related-post sections are outside it.",
    },
    "PastebinExtractor": {
        "headline": "h1",
        "body": ".source",
        "mode": "body",
        "reason": "Pastebin publishes source text, not paragraphs, in .source.",
    },
    "SBNationExtractor": {
        "headline": 'meta[property="og:title"]',
        "headline_strip_suffix": r"\s*\|\s*SB Nation$",
        "body": "div.duet--article--dangerously-set-cms-markup",
        "mode": "paragraphs",
        "reason": "The semantic CMS-markup block is the fan post's prose, excluding page-layout, reply, rail, and footer content.",
    },
    "TechCrunchExtractor": {
        "headline": "h1.wp-block-post-title",
        "body": ".entry-content",
        "mode": "paragraphs",
        "reason": "entry-content contains article paragraphs; newsletter and event promotional modules are excluded by the definition.",
    },
    "ThoughtCatalogExtractor": {
        "headline": 'meta[property="og:title"]',
        "body": "article.wp-block-post-content",
        "mode": "paragraphs",
        "reason": "The current wp-block-post-content article is the published prose container, excluding related posts and the footer.",
    },
    "WeeklyAsciiJpExtractor": {
        "headline": 'meta[property="og:title"]',
        "headline_strip_suffix": r"\s*-\s*週刊アスキー$",
        "body": "#contents_detail",
        "mode": "paragraphs",
        "reason": "contents_detail is the publisher's article detail container; the ranking and recommendation blocks are outside it.",
    },
    "YomiuriCoJpExtractor": {
        "headline": "h1.title-article",
        "body": ".p-main-contents",
        "mode": "paragraphs",
        "reason": "p-main-contents is the article's prose container; the sidebar and related links are sibling sections.",
    },
}

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "source", "track", "wbr",
}
EXCLUDED_ANCESTORS = {"aside", "figcaption", "figure", "footer", "header", "nav"}


class Node:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []


class DOM(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def descendants(node):
    yield node
    for child in node.children:
        if isinstance(child, Node):
            yield from descendants(child)


def normalized(value):
    return re.sub(r"\s+", " ", value).strip()


def node_text(node):
    return normalized("".join(
        child if isinstance(child, str) else node_text(child)
        for child in node.children
    ))


def token_matches(node, token):
    attribute = re.search(r"\[([^\]]+)\]", token)
    if attribute:
        expression = attribute.group(1)
        token = token[:attribute.start()] + token[attribute.end():]
        match = re.fullmatch(r'([\w:-]+)(?:=(?:"([^"]*)"|\'([^\']*)\'|([^\s]+)))?', expression)
        if not match:
            return False
        name, quoted, single, plain = match.groups()
        expected = quoted if quoted is not None else single if single is not None else plain
        actual = node.attrs.get(name)
        if actual is None or (expected is not None and actual != expected):
            return False

    tag = re.split(r"[.#]", token)[0]
    if tag and node.tag != tag:
        return False
    identifier = re.search(r"#([\w-]+)", token)
    if identifier and node.attrs.get("id") != identifier.group(1):
        return False
    classes = set(node.attrs.get("class", "").split())
    return all(item in classes for item in re.findall(r"\.([\w-]+)", token))


def select(root, selector):
    tokens = selector.split()
    selected = []
    for node in descendants(root):
        if not token_matches(node, tokens[-1]):
            continue
        ancestor = node.parent
        for token in reversed(tokens[:-1]):
            while ancestor and not token_matches(ancestor, token):
                ancestor = ancestor.parent
            if ancestor is None:
                break
            ancestor = ancestor.parent
        else:
            selected.append(node)
    return selected


def has_excluded_ancestor(node):
    while node:
        if node.tag in EXCLUDED_ANCESTORS:
            return True
        node = node.parent
    return False


def top_level_matches(nodes):
    selected = set(nodes)
    return [
        node for node in nodes
        if not any(ancestor in selected for ancestor in ancestors(node))
    ]


def ancestors(node):
    node = node.parent
    while node:
        yield node
        node = node.parent


def sha256(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decode(raw, content_type):
    header_charset = re.search(r"charset=([\w-]+)", content_type, re.IGNORECASE)
    meta_charset = re.search(br"<meta[^>]+charset=[\"']?([\w-]+)", raw[:8192], re.IGNORECASE)
    encoding = (header_charset.group(1) if header_charset else
                meta_charset.group(1).decode("ascii") if meta_charset else "utf-8")
    return encoding, raw.decode(encoding, errors="strict")


def capture(url):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"})
    with urlopen(request, timeout=30) as response:
        raw = response.read()
        encoding, decoded = decode(raw, response.headers.get("Content-Type", ""))
        return {
            "attempted_at": datetime.now(timezone.utc).isoformat(),
            "http_status": response.status,
            "final_url": response.url,
            "content_type": response.headers.get("Content-Type", ""),
            "encoding": encoding,
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "decoded_utf8_sha256": sha256(decoded),
        }, decoded


def probe(html, url, output_format):
    completed = subprocess.run(
        [PROBE, "--definitions", SCOPED_DEFINITIONS, "--html", "/dev/stdin", "--url", url, "--format", output_format],
        input=html,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return json.loads(completed.stdout)


def rendered_markdown_text(markdown):
    markdown = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", markdown)
    markdown = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
    markdown = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", markdown)
    markdown = markdown.replace("**", "").replace("__", "").replace("`", "")
    rendered_dom = DOM()
    rendered_dom.feed(markdown)
    return node_text(rendered_dom.root)


def source_evidence(document, config):
    dom = DOM()
    dom.feed(document)
    headline_nodes = select(dom.root, config["headline"])
    if not headline_nodes:
        raise ValueError(f"missing source headline selector {config['headline']}")
    headline_node = headline_nodes[0]
    headline = headline_node.attrs.get("content") or headline_node.attrs.get("value") or node_text(headline_node)
    headline = re.sub(config.get("headline_strip_suffix", r"$^"), "", headline).strip()
    body_nodes = top_level_matches(select(dom.root, config["body"]))
    if not body_nodes:
        raise ValueError(f"source selector {config['body']} matched no nodes")

    if config["mode"] == "paragraphs":
        paragraphs = [
            normalized(node_text(node))
            for body_node in body_nodes
            for node in descendants(body_node)
            if node.tag == "p" and not has_excluded_ancestor(node) and normalized(node_text(node))
        ]
        if not paragraphs:
            raise ValueError(f"source selector {config['body']} contains no article paragraphs")
        return {
            "headline": headline,
            "headline_sha256": sha256(normalized(headline)),
            "headline_selector": config["headline"],
            "body_selector": config["body"],
            "body_selector_reason": config["reason"],
            "body_kind": "paragraphs",
            "paragraph_count": len(paragraphs),
            "paragraph_sha256": [sha256(paragraph) for paragraph in paragraphs],
            "paragraph_lengths": [len(paragraph) for paragraph in paragraphs],
        }, paragraphs

    body = normalized(" ".join(node_text(node) for node in body_nodes))
    if not body:
        raise ValueError(f"source selector {config['body']} contains no body text")
    return {
        "headline": headline,
        "headline_sha256": sha256(normalized(headline)),
        "headline_selector": config["headline"],
        "body_selector": config["body"],
        "body_selector_reason": config["reason"],
        "body_kind": "normalized-body-text",
        "normalized_body_sha256": sha256(body),
        "normalized_body_length": len(body),
    }, [body]


def parser_evidence(html, url, source, expected_parts):
    formats = {}
    normalized_parts = [normalized(part).casefold() for part in expected_parts]
    for output_format in ("html", "markdown", "text"):
        parsed = probe(html, url, output_format)
        content = parsed.get("content", "")
        if output_format == "html":
            rendered_dom = DOM()
            rendered_dom.feed(content)
            content = node_text(rendered_dom.root)
        elif output_format == "markdown":
            content = rendered_markdown_text(content)
        rendered = normalized(content).casefold()
        formats[output_format] = {
            "headline": parsed.get("title", ""),
            "headline_matches_source": normalized(parsed.get("title", "")).casefold() == normalized(source["headline"]).casefold(),
            "content_sha256": sha256(rendered),
            "content_length": len(rendered),
            "source_parts_present_anywhere": [part in rendered for part in normalized_parts],
        }
    return formats


def update_record(identifier):
    path = ROOT / "evidence/sites" / f"{identifier}.json"
    record = json.loads(path.read_text())
    config = SOURCES[identifier]
    capture_record, document = capture(record["live_capture"]["article_url"])
    source, expected_parts = source_evidence(document, config)
    formats = parser_evidence(document, capture_record["final_url"], source, expected_parts)
    record["independent_capture_2026_09_19"] = {
        "capture": capture_record,
        "source": source,
        "parser": {"formats": formats},
    }
    record["fresh_validation_superseded"] = {
        "replaced_by": "independent_capture_2026_09_19",
        "reason": "The prior comparison recorded only source/parser field-presence booleans. It did not establish independently selected source-body retention in parser output.",
        "historical_capture_preserved": True,
    }
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    return record


def main():
    identifiers = sys.argv[1:] or list(SOURCES)
    if set(identifiers) - set(SOURCES):
        raise SystemExit("unknown Issue 39 record")
    for identifier in identifiers:
        update_record(identifier)
    cohort_path = ROOT / "evidence/cohorts/39.json"
    cohort = json.loads(cohort_path.read_text())
    cohort_path.write_text(json.dumps(cohort, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
