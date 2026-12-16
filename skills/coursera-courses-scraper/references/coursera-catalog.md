# Coursera catalog pages, card markup and rights

The [Coursera Courses Scraper Apify Actor](https://apify.com/benthepythondev/coursera-courses-scraper) reads public Coursera catalog HTML over plain HTTP. This file records the page routes, redirect behavior, DOM selectors, structured blocks, rights and dated live probes used by the parser.

## Page scope

The Actor accepts any `http` or `https` URL on `coursera.org` or `www.coursera.org`, but only rows whose item URL path matches one of these routes are kept:

- `/learn/<slug>` for courses
- `/specializations/<slug>` for specializations
- `/professional-certificates/<slug>` for professional certificates

A single slug segment is required; deeper paths and other routes are rejected by the relevance filter. The parser does not request individual course pages, does not enter enrolled content, and does not follow pagination.

## Input and redirect behavior

The published example input requests `https://www.coursera.org/courses?query=data%20science`. On 2026-12-16 that URL answered HTTP 200 at the final URL `https://www.coursera.org/browse/data-science`. Both values are preserved on every row:

- `input_url`: requested search URL
- `source_url`: final URL actually fetched

A query filter in the requested URL may be dropped by the redirect. Inspect `source_url` before describing an export as a filtered search. Prefer the final browse URL directly when you want stable provenance.

Dated live probes on 2026-12-16 (HTTP GET with user agent `Mozilla/5.0 (compatible; ApifyDataBot/1.0)` and redirects followed):

| Requested URL | HTTP | Final URL | Parsed cards |
| --- | --- | --- | --- |
| `https://www.coursera.org/courses?query=data%20science` | 200 | `https://www.coursera.org/browse/data-science` | 4 |
| `https://www.coursera.org/browse/data-science` | 200 | same | 4 |
| `https://www.coursera.org/browse/computer-science` | 200 | same | supported cards present; first is Python for Everybody |
| `https://www.coursera.org/browse/business` | 200 | same | not parsed in this probe |
| `https://www.coursera.org/search?query=python` | 200 | same | not parsed in this probe |

## HTML card markup

Coursera renders product cards with `cds-` component classes. The Actor's HTML path works as follows:

1. Remove `script`, `style`, `noscript` and `svg` elements from the parsed document.
2. For every `a[href]`, find the nearest ancestor `div` whose class contains `cds-ProductCard-content`. Require the anchor to contain an `h3`.
3. `title` is the cleaned `h3` text.
4. `company` is the cleaned text of the first descendant with class `cds-ProductCard-partnerNames` inside that card.
5. `card_metadata` is the cleaned text of the first descendant with class `cds-CommonCard-metadata` inside that card.
6. `description` is left `null`; the card has no standalone course description in the tested markup.
7. The item URL is the anchor `href` resolved against the response URL. Duplicate item URLs within one page are removed.

On 2026-12-16 a data-science card looked like this (attributes trimmed):

```html
<div class="cds-ProductCard-content">
  <div class="cds-ProductCard-partnerInfo">
    <p class="cds-ProductCard-partnerNames css-4s48ix">Google</p>
  </div>
  <a href="/professional-certificates/google-data-analytics">
    <h3 class="cds-CommonCard-title css-6ecy9b">Google Data Analytics</h3>
  </a>
  <div class="cds-ProductCard-footer">
    <div class="cds-CommonCard-metadata">
      <p class="css-1leqd7o">★ 4.8 (183K) · Beginner · Professional Certificate · 6 months</p>
    </div>
  </div>
</div>
```

Links in surrounding FAQ prose or promotional blocks are not inside `cds-ProductCard-content`, so they do not become rows even when they point to a `/learn/` or `/courses` URL.

## Structured blocks

The Actor also inspects:

- `script[type="application/ld+json"]` JSON-LD blocks
- `script#__NEXT_DATA__` JSON

Objects from these blocks pass the same relevance filter and can add rows with `raw` and optional `description` and `company`. On the tested data-science page the two JSON-LD blocks were `FAQPage` and `BreadcrumbList`, and there was no `__NEXT_DATA__` block, so no structured rows were produced. The current HTML page therefore returns only card rows with the ten fields listed in [output-fields.md](output-fields.md).

## What the Actor does not do

- No JavaScript execution, browser automation, scrolling or pagination.
- No request to individual `/learn/`, `/specializations/` or `/professional-certificates/` pages.
- No login, cookies, enrolled content, video, quiz or certificate data.
- No proxy rotation or anti-bot bypass.
- No normalization of rating counts, prices, durations or credentials.
- No deduplication across input pages or across runs.
- No sentinel row for empty results; an empty page yields zero rows.

## Rights, terms and attribution

Coursera catalog pages are public pages. The Actor reads them with an ordinary HTTP client and a descriptive bot user agent. Users should review the [Coursera Terms of Use](https://www.coursera.org/about/terms) and the site's `robots.txt` at `https://www.coursera.org/robots.txt`, use a modest request volume, and keep the recorded source URLs with any export.

Course titles, provider names, ratings and catalog metadata belong to Coursera and the named providers. Coursera and provider names are trademarks of their respective owners. This skill and the Actor are independent tools and are not affiliated with, sponsored by or endorsed by Coursera. The Actor returns public catalog snapshots, not proof of accreditation, job placement, current pricing, enrollment availability or access to paid learning material. Check the linked course page before making a training purchase or recommendation.

## Dated observations

- 2026-09-11: public run `DXP2ZPhP8gRte2Pdj` (build 1.0.6) returned three rows for the default search URL with `maxResults: 3`; the first was Google Data Analytics with label `★ 4.8 (182K) · Beginner · Professional Certificate · 6 months`.
- 2026-12-16: the same search URL redirected to `https://www.coursera.org/browse/data-science`, answered HTTP 200, and yielded four cards; the first card label showed `183K` reviews. `scripts/verify_source.py --check` re-checks the live structure and stable sample fields.
- 2026-12-16: public Actor metadata reported Actor ID `ncvXbN4CAaicNc8kV`, latest build 1.0.6, categories Business, Lead generation and Automation, limited permissions with `datasets.write`, 149 total runs, 2 total users and 29 SUCCEEDED public runs in the last 30 days with 0 failed, timed-out or aborted.
