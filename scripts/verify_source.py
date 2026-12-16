#!/usr/bin/env python3
"""Verify the live Coursera catalog page and the committed sample row.

The card parser mirrors the Actor's HTML card path with the Python standard
library only: anchors inside div.cds-ProductCard-content with an h3 heading,
provider from .cds-ProductCard-partnerNames and metadata from
.cds-CommonCard-metadata. Run with --check to validate the committed sample
and confirm the live page still delivers supported cards.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
SAMPLE = (
    ROOT / "skills" / "coursera-courses-scraper" / "examples" / "real-sample-output.json"
)
DEFAULT_URL = "https://www.coursera.org/courses?query=data%20science"
EXPECTED_FINAL_URL = "https://www.coursera.org/browse/data-science"
SOURCE_NAME = "coursera-courses-scraper"
SOURCE_KIND = "courses"
USER_AGENT = "Mozilla/5.0 (compatible; ApifyDataBot/1.0)"
ITEM_PATH = re.compile(r"/(?:learn|specializations|professional-certificates)/[^/]+/?$")
NOISE_RE = re.compile(
    r"\b(log in|sign up|pricing|privacy|terms|cookie|contact us|about us|careers|blog|"
    r"help|support|documentation|docs|home|login|menu)\b",
    re.I,
)
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
}
SAMPLE_FIELDS = (
    "source", "kind", "index", "title", "url", "description", "company",
    "card_metadata", "input_url", "source_url",
)


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict, parent: "Node | None") -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list = []
        self.parent = parent


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if data and self.stack[-1].tag not in ("script", "style"):
            self.stack[-1].children.append(data)


def parse_html(text: str) -> Node:
    builder = _TreeBuilder()
    builder.feed(text)
    builder.close()
    return builder.root


def iter_nodes(node: Node):
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        for child in reversed(current.children):
            if isinstance(child, Node):
                stack.append(child)


def text_content(node: Node) -> str:
    parts: list[str] = []
    stack = [node]
    while stack:
        current = stack.pop()
        for child in reversed(current.children):
            if isinstance(child, str):
                parts.append(child)
            else:
                stack.append(child)
    return "".join(parts)


def has_class(node: Node, token: str) -> bool:
    return token in node.attrs.get("class", "").split()


def find_first(node: Node, token: str) -> Node | None:
    for candidate in iter_nodes(node):
        if candidate is node:
            continue
        if has_class(candidate, token):
            return candidate
    return None


def find_h3(node: Node) -> Node | None:
    for candidate in iter_nodes(node):
        if candidate is not node and candidate.tag == "h3":
            return candidate
    return None


def find_card(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.tag == "div" and has_class(current, "cds-ProductCard-content"):
            return current
        current = current.parent
    return None


def clean(value) -> str:
    value = unescape(str(value or ""))
    value = re.sub(r"\s+", " ", value)
    return value.strip(" \t\r\n-|\u2022")


def absolute(base: str, href: str | None) -> str | None:
    if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
        return None
    return urljoin(base, href)


def looks_relevant(url: str, title: str) -> bool:
    if not title or len(title) < 2 or NOISE_RE.fullmatch(title):
        return False
    parsed = urlparse(url or "")
    return (
        parsed.scheme in {"http", "https"}
        and parsed.hostname in {"coursera.org", "www.coursera.org"}
        and bool(ITEM_PATH.fullmatch(parsed.path))
    )


def extract_cards(text: str, base_url: str, max_results: int | None = None) -> list[dict]:
    root = parse_html(text)
    rows: list[dict] = []
    seen: set[str] = set()
    for anchor in iter_nodes(root):
        if anchor.tag != "a" or "href" not in anchor.attrs:
            continue
        href = absolute(base_url, anchor.attrs.get("href"))
        if not href:
            continue
        card = find_card(anchor)
        heading = find_h3(anchor) if card is not None else None
        if card is None or heading is None:
            continue
        title = clean(text_content(heading))
        key = href.split("?")[0].split("#")[0].rstrip("/")
        if key in seen:
            continue
        provider = find_first(card, "cds-ProductCard-partnerNames")
        metadata = find_first(card, "cds-CommonCard-metadata")
        company = clean(text_content(provider)) if provider is not None else None
        card_metadata = clean(text_content(metadata)) if metadata is not None else None
        if not looks_relevant(href, title):
            continue
        rows.append({
            "source": SOURCE_NAME,
            "kind": SOURCE_KIND,
            "index": len(rows) + 1,
            "title": title,
            "url": href,
            "description": None,
            "company": company,
            "card_metadata": card_metadata,
        })
        seen.add(key)
        if max_results is not None and len(rows) >= max_results:
            break
    return rows


def fetch_page(url: str, timeout: int = 30) -> tuple[int, str, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "X-IE-Probe": "1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, resp.geturl(), body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        return exc.code, url, body
    except urllib.error.URLError as exc:
        raise RuntimeError(f"request failed for {url}: {exc.reason}") from exc


def validate_sample(sample: dict) -> list[str]:
    errors: list[str] = []
    if set(sample) != set(SAMPLE_FIELDS):
        errors.append(f"sample fields differ: {sorted(sample)}")
        return errors
    if sample.get("source") != SOURCE_NAME:
        errors.append("sample source is not coursera-courses-scraper")
    if sample.get("kind") != SOURCE_KIND:
        errors.append("sample kind is not courses")
    if not isinstance(sample.get("index"), int) or sample["index"] < 1:
        errors.append("sample index must be a positive integer")
    title = sample.get("title")
    if not isinstance(title, str) or len(title) < 2:
        errors.append("sample title is missing")
    url = sample.get("url")
    if not isinstance(url, str) or not looks_relevant(url, title or ""):
        errors.append("sample url is not a supported Coursera item URL")
    if sample.get("description") is not None:
        errors.append("sample description must stay null for an HTML card")
    if not isinstance(sample.get("company"), str) or not sample["company"]:
        errors.append("sample company provider is missing")
    metadata = sample.get("card_metadata")
    if not isinstance(metadata, str) or not metadata:
        errors.append("sample card_metadata is missing")
    if sample.get("input_url") != DEFAULT_URL:
        errors.append("sample input_url differs from the documented example input")
    if sample.get("source_url") != EXPECTED_FINAL_URL:
        errors.append("sample source_url differs from the documented redirect target")
    return errors


def check_live(url: str, max_results: int, sample: dict) -> int:
    errors = validate_sample(sample)
    if errors:
        for error in errors:
            print(f"error: {error}")
        return 1
    try:
        status, final_url, body = fetch_page(url)
    except RuntimeError as exc:
        print(f"error: {exc}")
        return 1
    if status != 200:
        print(f"error: live Coursera page answered HTTP {status} for {url}")
        return 1
    if url == DEFAULT_URL and final_url.rstrip("/") != EXPECTED_FINAL_URL:
        print(
            f"error: {DEFAULT_URL} resolved to {final_url}, expected {EXPECTED_FINAL_URL}; "
            "update the documented redirect before publishing"
        )
        return 1
    cards = extract_cards(body, final_url, max_results)
    if not cards:
        print(f"error: live page at {final_url} returned no supported item cards")
        return 1
    all_cards = extract_cards(body, final_url, None)
    first = cards[0]
    for field in ("title", "url", "company"):
        if not first.get(field):
            print(f"error: live first card has empty {field}")
            return 1
    live_by_url = {row["url"]: row for row in all_cards}
    sample_check = "sample item not in the current page cards"
    if sample["url"] in live_by_url:
        live_row = live_by_url[sample["url"]]
        stable_match = all(
            live_row.get(field) == sample.get(field) for field in ("title", "url", "company")
        )
        if not stable_match:
            print(f"error: live card drift on stable fields for {sample['url']}")
            return 1
        sample_check = "sample item still present"
        if live_row.get("card_metadata") != sample.get("card_metadata"):
            sample_check += " (rating label drifted, metadata drift allowed)"
    print(
        f"ok: live Coursera page HTTP {status} at {final_url}, {len(all_cards)} cards, "
        f"first {first['title']!r} ({first['company']}), metadata {first['card_metadata']!r}; "
        f"{sample_check}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the Coursera catalog page parse")
    parser.add_argument("--url", default=DEFAULT_URL, help="Coursera page URL to parse.")
    parser.add_argument("--max-results", type=int, default=3, help="Rows to print or check.")
    parser.add_argument(
        "--check", action="store_true",
        help="Validate the committed sample and confirm the live page still yields cards.",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.max_results <= 1000:
        print("error: --max-results must be between 1 and 1000", file=sys.stderr)
        return 2
    if args.check:
        if not SAMPLE.is_file():
            print(f"error: missing sample file {SAMPLE}")
            return 1
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
        return check_live(args.url, args.max_results, sample)
    try:
        status, final_url, body = fetch_page(args.url)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if status != 200:
        print(f"error: HTTP {status} for {args.url}", file=sys.stderr)
        return 1
    rows = extract_cards(body, final_url, args.max_results)
    for row in rows:
        row["input_url"] = args.url
        row["source_url"] = final_url
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
