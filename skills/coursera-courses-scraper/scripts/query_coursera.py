#!/usr/bin/env python3
"""Run the Coursera Courses Scraper Apify Actor from the CLI.

Standard library only. Prints catalog-card rows as JSON. Use --dry-run to see
the exact request and charge cap without making a paid call. maxResults applies
per input URL, so the worst-case cap multiplies by the number of URLs.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~coursera-courses-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.0025
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000
MEMORY_MB = 512
DEFAULT_URL = "https://www.coursera.org/courses?query=data%20science"
COURSERA_HOSTS = {"coursera.org", "www.coursera.org"}
REDIRECT_NOTE = (
    "Coursera /courses?query=... URLs can redirect to /browse/... and the query "
    "filter may not survive; keep both input_url and source_url from the rows to "
    "see the page that was actually read."
)


def validate_url(value: str) -> str:
    url = (value or "").strip()
    if not url:
        raise ValueError("each --url must be a non-empty URL")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in COURSERA_HOSTS:
        raise ValueError(
            f"--url must be an http(s) URL on coursera.org or www.coursera.org: {url}"
        )
    if not parsed.path or parsed.path == "":
        raise ValueError(f"--url needs a catalog path: {url}")
    return url


def build_payload(args: argparse.Namespace) -> dict:
    raw_urls = args.urls or [DEFAULT_URL]
    urls: list[str] = []
    for raw in raw_urls:
        url = validate_url(raw)
        if url in urls:
            raise ValueError(f"duplicate --url would be billed twice: {url}")
        urls.append(url)
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")
    return {"searchUrls": urls, "maxResults": args.max_results}


def estimate_rows(payload: dict) -> int:
    return len(payload["searchUrls"]) * payload["maxResults"]


def estimate_cost(payload: dict) -> float:
    return round(estimate_rows(payload) * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return estimate_cost(payload)


def request_url(cap: float, timeout: int) -> str:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": MEMORY_MB,
    })
    return f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"


def run_request(payload: dict, cap: float, timeout: int, token: str,
                base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": MEMORY_MB,
    })
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "coursera-courses-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def is_courses_search_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    return parsed.path.rstrip("/") == "/courses"


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the Coursera Courses Scraper Apify Actor and print JSON rows.",
        epilog=(
            "Cost: $0.0025 per saved card plus a $0.00005 Actor Start event on the "
            "Apify Free plan at 512 MB. maxResults applies per input URL, so the "
            "worst-case cap is URL count * maxResults * $0.0025 + $0.00005. The "
            "Actor reads public Coursera catalog HTML only: no login, no course "
            "content and no JavaScript rendering. An Apify token is required."
        ),
    )
    p.add_argument("--url", dest="urls", action="append", default=None,
                   help="Coursera catalog URL to scrape; repeat for multiple URLs. "
                        "Default is the data science search example.")
    p.add_argument("--max-results", type=int, default=3,
                   help="Maximum rows per URL, 1 to 1000 (default 3; Actor schema default 25).")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is the worst-case estimate.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        rows_estimate = estimate_rows(payload)
        estimate = estimate_cost(payload)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    notes = (
        [REDIRECT_NOTE]
        if any(is_courses_search_url(url) for url in payload["searchUrls"])
        else []
    )

    if args.dry_run:
        result = {
            "dry_run": True,
            "method": "POST",
            "url": request_url(cap, args.timeout),
            "headers": {"Authorization": "Bearer <APIFY_TOKEN>", "Content-Type": "application/json"},
            "body": payload,
            "estimated_rows": rows_estimate,
            "estimated_cost_usd": estimate,
            "max_total_charge_usd": cap,
            "memory_mb": MEMORY_MB,
            "warnings": [],
            "notes": notes,
            "note": (
                "The cap is worst-case; billing counts rows pushed to the dataset. "
                "maxResults applies per input URL, so two URLs with maxResults 5 can "
                "save up to 10 rows. Only item cards in the initial HTTP response are "
                "accepted; there is no pagination, scrolling or JavaScript rendering. "
                "If any input URL fails after three attempts the run is marked FAILED, "
                "though rows from successful pages stay in the dataset."
            ),
        }
        print(json.dumps(result, indent=2))
        return 0

    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        pathlib.Path(args.output).write_text(text, encoding="utf-8")
        print(json.dumps({
            "rows": len(rows),
            "output": args.output,
            "estimated_rows": rows_estimate,
            "max_total_charge_usd": cap,
        }))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
