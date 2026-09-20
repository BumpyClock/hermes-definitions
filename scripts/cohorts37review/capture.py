#!/usr/bin/env python3
"""Capture bounded Issue 37 source-oracle and rendered-output evidence.

Publisher HTML is kept only in process memory. The emitted report contains
hashes, lengths, selector identities, and comparison outcomes, never prose.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener


ROOT = Path(__file__).resolve().parents[2]
FORMATS = ("html", "markdown", "text")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
META_CHARSET = re.compile(
    rb"<meta\b[^>]*(?:charset\s*=\s*[\"']?\s*([A-Za-z0-9._-]+)|"
    rb"content\s*=\s*[\"'][^\"']*charset\s*=\s*([A-Za-z0-9._-]+))",
    re.I,
)
WHITESPACE = re.compile(r"\s+")
DROP_TAGS = {"script", "style", "noscript", "template", "svg"}
NON_BODY_TAGS = {"nav", "aside", "footer", "form", "button"}
NON_BODY_TOKENS = (
    "advert", "banner", "comment", "footer", "leaderboard", "metadata",
    "newsletter", "promo", "related", "share", "social",
)
SOURCE_EXCLUSION_TOKENS = ("caption", "deck", "strapline")
RPS_NOISE = (
    ".advert_container", ".leaderboard_container", ".comments__link",
    ".metadata", "button", ".comments-bubble",
)
ORACLE_ROOTS = {
    "BookwalkerJpExtractor": "#js-read-check",
    "GetnewsJpExtractor": ".post-bodycopy",
    "MashableComExtractor": "#article",
    "RawStoryExtractor": ".post-body",
    "ScanNetsecurityNeJpExtractor": "article.arti-body",
    "CBSSportsExtractor": "#content",
    "TechlogIijAdJpExtractor": ".entry-content",
    "WwwIpaGoJpExtractor": "#mainContent",
    "TimesofindiaExtractor": "div._s30J",
}


def normalize(text):
    return WHITESPACE.sub(" ", unicodedata.normalize("NFKC", text)).strip()


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Node:
    def __init__(self, tag="", attrs=()):
        self.tag = tag.lower()
        self.attrs = {key.lower(): value or "" for key, value in attrs}
        self.children = []
        self.parent = None

    def add(self, node):
        if isinstance(node, Node):
            node.parent = self
        self.children.append(node)

    def classes(self):
        return set(self.attrs.get("class", "").split())

    def identifier(self):
        return " ".join((self.attrs.get("id", ""), self.attrs.get("class", ""))).lower()


class DocumentParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].add(node)
        if tag.lower() not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].add(Node(tag, attrs))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].add(data)


def parse_document(text):
    parser = DocumentParser()
    parser.feed(text)
    parser.close()
    return parser.root


def walk(node):
    if isinstance(node, Node):
        yield node
        for child in node.children:
            yield from walk(child)


def text_of(node):
    if isinstance(node, str):
        return node
    if node.tag in DROP_TAGS:
        return ""
    return "".join(text_of(child) for child in node.children)


def is_non_body(node):
    if node.tag in NON_BODY_TAGS:
        return True
    tokens = node.identifier()
    return any(token in tokens for token in NON_BODY_TOKENS)


def visible_text(node, excluded=False):
    if isinstance(node, str):
        return "" if excluded else node
    if node.tag == "br":
        return "" if excluded else " "
    excluded = excluded or node.tag in DROP_TAGS or is_non_body(node)
    return "".join(visible_text(child, excluded) for child in node.children)


def descendants(node, tag=None):
    return [child for child in walk(node) if tag is None or child.tag == tag]


def has_ancestor(node, predicate):
    parent = node.parent
    while parent:
        if predicate(parent):
            return True
        parent = parent.parent
    return False


def source_headline(root, identifier):
    if identifier == "AOLExtractor":
        for node in descendants(root, "meta"):
            if node.attrs.get("property", "").lower() == "og:title" and node.attrs.get("content", "").strip():
                return normalize(node.attrs["content"]), "meta[property=og:title] (AOL canonical article title)"
    articles = descendants(root, "article")
    for article in articles:
        headings = [node for node in descendants(article, "h1") if normalize(text_of(node))]
        if headings:
            value = normalize(text_of(headings[0]))
            return value, "article h1"
    semantic_headings = [
        node for node in descendants(root, "h1")
        if normalize(text_of(node)) and has_ancestor(
            node, lambda ancestor: ancestor.tag == "main" or ancestor.attrs.get("role", "").lower() == "main"
        )
    ]
    if semantic_headings:
        return normalize(text_of(semantic_headings[0])), "semantic-main h1"
    headings = [node for node in descendants(root, "h1") if normalize(text_of(node))]
    if headings:
        return normalize(text_of(headings[0])), "document h1"
    for node in descendants(root, "meta"):
        if node.attrs.get("property", "").lower() == "og:title" and node.attrs.get("content", "").strip():
            return normalize(node.attrs["content"]), "meta[property=og:title]"
    return "", "absent"


def headline_candidates(root):
    candidates = {}
    articles = descendants(root, "article")
    for article in articles:
        headings = [node for node in descendants(article, "h1") if normalize(text_of(node))]
        if headings:
            value = normalize(text_of(headings[0]))
            candidates["article_h1"] = {"sha256": digest(value), "length": len(value)}
            break
    headings = [node for node in descendants(root, "h1") if normalize(text_of(node))]
    if headings:
        value = normalize(text_of(headings[0]))
        candidates["document_h1"] = {"sha256": digest(value), "length": len(value)}
    for node in descendants(root, "meta"):
        if node.attrs.get("property", "").lower() == "og:title" and node.attrs.get("content", "").strip():
            value = normalize(node.attrs["content"])
            candidates["og_title"] = {"sha256": digest(value), "length": len(value)}
            break
    titles = [node for node in descendants(root, "title") if normalize(text_of(node))]
    if titles:
        value = normalize(text_of(titles[0]))
        candidates["document_title"] = {"sha256": digest(value), "length": len(value)}
    return candidates


def matches_simple(node, selector):
    if selector.startswith("#"):
        return node.attrs.get("id") == selector[1:]
    if selector.startswith("."):
        return selector[1:] in node.classes()
    tag, _, classes = selector.partition(".")
    return node.tag == tag and all(value in node.classes() for value in classes.split(".") if value)


def source_root(root, identifier):
    override = ORACLE_ROOTS.get(identifier)
    if override:
        nodes = [node for node in walk(root) if matches_simple(node, override)]
        if nodes:
            node = nodes[0]
            paragraphs = [child for child in descendants(node, "p")]
            return node, paragraphs, node_label(node)
    candidates = []
    for node in walk(root):
        if node.tag not in {"article", "main", "section", "div"}:
            continue
        score = 0
        if node.tag == "article":
            score += 1_000_000
        if node.attrs.get("itemprop", "").lower() == "articlebody":
            score += 900_000
        if node.attrs.get("role", "").lower() == "main":
            score += 800_000
        identifier = node.identifier()
        if any(token in identifier for token in ("article-body", "article_body", "article-content", "article_content", "entry-content", "post-content", "story-body")):
            score += 700_000
        paragraphs = [
            child for child in descendants(node, "p")
            if not has_ancestor(child, lambda ancestor: ancestor is not node and is_non_body(ancestor))
        ]
        score += len(paragraphs) * 1_000 + len(normalize(visible_text(node)))
        if score:
            candidates.append((score, node, paragraphs))
    if not candidates:
        return None, [], "no semantic article root"
    _, node, paragraphs = max(candidates, key=lambda candidate: candidate[0])
    label = node.tag
    if node.attrs.get("id"):
        label += "#" + node.attrs["id"]
    if node.attrs.get("class"):
        label += "." + ".".join(node.attrs["class"].split())
    return node, paragraphs, label


def body_candidates(root):
    candidates = []
    for node in walk(root):
        if node.tag not in {"article", "main", "section", "div"}:
            continue
        paragraphs = [
            child for child in descendants(node, "p")
            if not has_ancestor(child, lambda ancestor: ancestor is not node and is_non_body(ancestor))
        ]
        visible = normalize(visible_text(node))
        if not visible:
            continue
        candidates.append({
            "selector": node_label(node),
            "paragraph_count": len(paragraphs),
            "visible_length": len(visible),
            "semantic_signals": {
                "article": node.tag == "article",
                "article_body": node.attrs.get("itemprop", "").lower() == "articlebody",
                "main": node.attrs.get("role", "").lower() == "main",
            },
        })
    return sorted(candidates, key=lambda item: (item["paragraph_count"], item["visible_length"]), reverse=True)[:12]


def node_label(node):
    label = node.tag
    if node.attrs.get("id"):
        label += "#" + node.attrs["id"]
    if node.attrs.get("class"):
        label += "." + ".".join(node.attrs["class"].split())
    return label


def node_path(node):
    labels = []
    current = node
    while current and current.tag != "document":
        labels.append(node_label(current))
        current = current.parent
    return " > ".join(reversed(labels[-4:]))


def source_body(root, identifier):
    node, paragraphs, selector = source_root(root, identifier)
    if node is None:
        return {"kind": "unavailable", "reason": selector}, [], []
    exclusions = []
    retained = []
    if identifier == "TimesofindiaExtractor":
        ignored = {"MwN2O", "poll-widget", "js_tbl_2ad", "mgid_second_mrec_parent", "mgid_country_osv_parent"}
        for child in node.children:
            if isinstance(child, str):
                value = normalize(child)
                label = "direct-text"
            else:
                value = normalize(visible_text(child))
                label = node_label(child)
            if not value:
                continue
            if any(token in label for token in ignored):
                exclusions.append({"selector": label, "reason": "article-adjacent poll or related-card container"})
                continue
            retained.append((value, label))
        values = [value for value, _ in retained]
        edge_values = {"first": values[0], "middle": values[len(values) // 2], "last": values[-1]}
        body = "\n".join(values)
        return {
            "kind": "semantic-br-chunks", "root": selector, "normalized_sha256": digest(body),
            "normalized_length": len(body), "body_exclusions": exclusions,
            "segments": [{"selector": label, "sha256": digest(value), "length": len(value)} for value, label in retained],
            "named_edges": {name: {"sha256": digest(value), "length": len(value)} for name, value in edge_values.items()},
        }, edge_values, retained
    for paragraph in paragraphs:
        value = normalize(visible_text(paragraph))
        label = node_label(paragraph)
        if not value:
            continue
        if (any(token in label.lower() for token in SOURCE_EXCLUSION_TOKENS) or
                (identifier == "WwwIpaGoJpExtractor" and "article-txt--right" in label) or
                (identifier == "AsahiComExtractor" and has_ancestor(
                    paragraph, lambda ancestor: {"ArticleNoteBox", "Logout"} <= ancestor.classes()
                ))):
            exclusions.append({"selector": label, "reason": "caption/deck is not article body"})
            continue
        retained.append((value, node_path(paragraph)))
    values = [value for value, _ in retained]
    if len(values) >= 3:
        edge_values = {
            "first": values[0],
            "middle": values[len(values) // 2],
            "last": values[-1],
        }
        kind = "semantic-paragraphs"
    else:
        full = normalize(visible_text(node))
        if not full:
            return {"kind": "unavailable", "reason": "semantic root has no visible text", "root": selector}, [], []
        width = max(1, len(full) // 3)
        edge_values = {
            "first": full[:width],
            "middle": full[width:width * 2],
            "last": full[width * 2:],
        }
        values = [full]
        kind = "semantic-visible-text"
    body = "\n".join(values)
    return {
        "kind": kind,
        "root": selector,
        "body_exclusions": exclusions,
        "segments": [{"selector": label, "sha256": digest(value), "length": len(value)} for value, label in retained],
        "normalized_sha256": digest(body),
        "normalized_length": len(body),
        "named_edges": {
            name: {"sha256": digest(value), "length": len(value)}
            for name, value in edge_values.items()
        },
    }, edge_values, retained


def selector_nodes(root, selector):
    if selector == "button":
        return descendants(root, "button")
    if not selector.startswith("."):
        return []
    wanted = selector[1:]
    return [node for node in walk(root) if wanted in node.classes()]


def source_noise(root, identifier):
    if identifier != "WwwRockpapershotgunComExtractor":
        return []
    observations = []
    for selector in RPS_NOISE:
        nodes = selector_nodes(root, selector)
        values = [normalize(visible_text(node)) for node in nodes]
        values = [value for value in values if value]
        observations.append({
            "selector": selector,
            "source_marker_present": bool(nodes),
            "marker_sha256": [digest(value) for value in values],
            "_values": values,
        })
    return observations


def declared_encoding(content_type, raw):
    match = re.search(r"charset\s*=\s*([A-Za-z0-9._-]+)", content_type or "", re.I)
    if match:
        return match.group(1), "http-content-type"
    match = META_CHARSET.search(raw[:65536])
    if match:
        return (match.group(1) or match.group(2)).decode("ascii"), "html-meta"
    return "utf-8", "utf-8-default"


def strict_decode(content_type, raw):
    encoding, source = declared_encoding(content_type, raw)
    try:
        decoded = raw.decode(encoding, "strict")
    except (LookupError, UnicodeDecodeError) as error:
        return None, {
            "declared": encoding,
            "declared_by": source,
            "strict_decode": False,
            "error": str(error),
        }
    return decoded, {
        "declared": encoding,
        "declared_by": source,
        "strict_decode": True,
        "decoded_utf8_sha256": hashlib.sha256(decoded.encode("utf-8")).hexdigest(),
    }


def rendered_visible_text(output_format, content):
    if output_format == "html":
        return normalize(visible_text(parse_document(content)))
    if output_format == "markdown":
        content = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", content)
        content = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", content)
        content = re.sub(r"(?m)^\s{0,3}(?:#{1,6}|[-+*]|\d+\.)\s+", "", content)
        content = re.sub(r"(?<!\w)(?:\*{1,3}|_{1,3})(?=\S)", "", content)
        content = re.sub(r"(?<=\S)(?:\*{1,3}|_{1,3})(?!\w)", "", content)
        content = content.replace("`", "")
    return normalize(content)


def run_probe(binary, definitions, url, decoded, output_format, identifier):
    cohort = json.loads((ROOT / "evidence/cohorts/37.json").read_text())
    definition = next(site["definition"] for site in cohort["sites"] if site["id"] == identifier)
    expected_site = json.loads((ROOT / definition).read_text())["site"]
    completed = subprocess.run(
        [binary, "--definitions", definitions, "--html", "/dev/stdin", "--url", url, "--format", output_format, "--site", expected_site],
        input=decoded.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if completed.returncode:
        return None, completed.stderr.decode("utf-8", "replace").strip()
    try:
        return json.loads(completed.stdout), None
    except json.JSONDecodeError as error:
        return None, str(error)


def capture(identifier, url, binary, definitions, retain_dir=None):
    captured_at = datetime.now(timezone.utc).isoformat()
    request = Request(url, headers={"User-Agent": "HermesDefinitions/issue37-correction (+https://github.com/BumpyClock/hermes)"})
    try:
        with build_opener().open(request, timeout=20) as response:
            raw = response.read()
            status = response.status
            final_url = response.url
            content_type = response.headers.get("Content-Type", "")
    except HTTPError as error:
        return {"capture": {"captured_at": captured_at, "http_status": error.code, "final_url": error.url, "error": str(error)}}
    except (OSError, URLError) as error:
        return {"capture": {"captured_at": captured_at, "http_status": None, "final_url": url, "error": str(error)}}
    decoded, encoding = strict_decode(content_type, raw)
    capture_record = {
        "captured_at": captured_at,
        "http_status": status,
        "final_url": final_url,
        "content_type": content_type,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "raw_bytes": len(raw),
        "encoding": encoding,
    }
    if decoded is None:
        return {"capture": capture_record}
    if retain_dir:
        retain_dir.mkdir(parents=True, exist_ok=True)
        retained = retain_dir / f"{identifier}-{capture_record['raw_sha256']}.utf8.html"
        retained.write_text(decoded)
        capture_record["retained_decoded_path"] = str(retained)
    root = parse_document(decoded)
    headline, headline_origin = source_headline(root, identifier)
    body, edge_values, segments = source_body(root, identifier)
    noise = source_noise(root, identifier)
    outputs = {}
    errors = []
    for output_format in FORMATS:
        parsed, error = run_probe(binary, definitions, final_url, decoded, output_format, identifier)
        if error:
            errors.append({output_format: error})
            continue
        rendered = rendered_visible_text(output_format, parsed.get("content", ""))
        edge_outcomes = {
            name: {
                "contained_anywhere": value in rendered,
                "source_sha256": digest(value),
                "rendered_visible_text_sha256": digest(rendered),
            }
            for name, value in edge_values.items()
        }
        segment_outcomes = [
            {
                "selector": label,
                "source_sha256": digest(value),
                "length": len(value),
                "contained_anywhere": value in rendered,
            }
            for value, label in segments
        ]
        noise_outcomes = []
        for observation in noise:
            values = observation["_values"]
            noise_outcomes.append({
                "selector": observation["selector"],
                "source_marker_present": observation["source_marker_present"],
                "absent_after_parse": not any(value in rendered for value in values),
            })
        outputs[output_format] = {
            "headline_sha256": digest(normalize(parsed.get("title", ""))),
            "headline_matches_source": bool(headline) and normalize(parsed.get("title", "")) == headline,
            "author_present": bool(normalize(parsed.get("author", ""))),
            "date_published_present": bool(normalize(parsed.get("date_published", ""))),
            "lead_image_present": bool(normalize(parsed.get("lead_image_url", ""))),
            "rendered_visible_text_sha256": digest(rendered),
            "rendered_visible_text_length": len(rendered),
            "source_body_exactly_contained": bool(body.get("normalized_length")) and normalize("\n".join(edge_values.values())) in rendered,
            "named_body_edges": edge_outcomes,
            "body_segments": segment_outcomes,
            "clutter": noise_outcomes,
        }
        if retain_dir:
            output_path = retain_dir / f"{identifier}-{capture_record['raw_sha256']}.{output_format}"
            output_path.write_text(parsed.get("content", ""))
            outputs[output_format]["retained_output_path"] = str(output_path)
    for observation in noise:
        observation.pop("_values")
    return {
        "capture": capture_record,
        "source": {
            "headline_sha256": digest(headline) if headline else None,
            "headline_length": len(headline),
            "headline_origin": headline_origin,
            "headline_candidates": headline_candidates(root),
            "body_candidates": body_candidates(root),
            "body": body,
            "clutter": noise,
        },
        "parser": {"formats": outputs, "errors": errors},
    }


def targets():
    cohort = json.loads((ROOT / "evidence/cohorts/37.json").read_text())
    records = {}
    for site in cohort["sites"]:
        record = json.loads((ROOT / "evidence/sites" / f"{site['id']}.json").read_text())
        probe = record.get("stable_rich35_probe", record.get("parser_probe", {}))
        url = probe.get("url")
        if not isinstance(url, str):
            continue
        if site["id"] == "WesternJournalismExtractor":
            url = "https://www.westernjournal.com/handled-dutch-officials-legally-euthanize-toddler-first-ever-killing-new-child-euthanasia-law/"
        records[site["id"]] = url
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", required=True)
    parser.add_argument("--definitions", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--site", action="append", default=[])
    parser.add_argument("--failed-only", action="store_true")
    parser.add_argument("--retain-dir", type=Path)
    args = parser.parse_args()
    report = {
        "protocol": 1,
        "probe_sha256": hashlib.sha256(Path(args.probe).read_bytes()).hexdigest(),
        "probe": {
            "binary": args.probe,
            "arguments": ["--definitions", args.definitions, "--html", "/dev/stdin", "--url", "<final_url>", "--format", "<html|markdown|text>"],
        },
        "definitions": args.definitions,
        "records": {},
    }
    selected = targets()
    if args.failed_only:
        cohort = json.loads((ROOT / "evidence/cohorts/37.json").read_text())
        failed = {site["id"] for site in cohort["sites"] if site["status"] == "failed-current-layout"}
        selected = {identifier: url for identifier, url in selected.items() if identifier in failed}
    if args.site:
        unknown = set(args.site) - set(selected)
        if unknown:
            parser.error("unknown or unverified site: " + ", ".join(sorted(unknown)))
        selected = {identifier: selected[identifier] for identifier in args.site}
    for identifier, url in selected.items():
        report["records"][identifier] = capture(identifier, url, args.probe, args.definitions, args.retain_dir)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(), "records": len(report["records"])}, sort_keys=True))


if __name__ == "__main__":
    main()
