# Actor inputs, request behavior and cost caps

The [Coursera Courses Scraper Apify Actor](https://apify.com/benthepythondev/coursera-courses-scraper) reads public Coursera catalog pages over plain HTTP and saves one row per accepted item card. This file records the input schema, source behavior, failure semantics, permissions and pricing observed on 2026-12-16 from the public Apify API and the Actor source at `coursera-courses-scraper/apify-actor/src/main.py`.

## Input schema

| Key | Type | Required | Default | Constraints | Description |
| --- | --- | --- | --- | --- | --- |
| `searchUrls` | array of strings | no | `["https://www.coursera.org/courses?query=data%20science"]` | Public page URLs | Directory, search or category URLs to scrape. The source wraps a single string in a list. |
| `maxResults` | integer | no | `25` in schema | `minimum: 1`, `maximum: 1000` | Maximum rows saved for each input URL. Prefill in Console is `10`. |

The schema has no required keys, so an empty input `{}` runs against the default data-science search URL with `maxResults` 25. The public Actor API `exampleRunInput` on 2026-12-16 showed `maxResults: 5`; the README Task example uses `3`.

## Source fallbacks

The source at `src/main.py` reads input as follows:

- URLs: `inp.get("searchUrls") or inp.get("urls") or inp.get("startUrls") or DEFAULT_URLS`. Only `searchUrls` is published in the schema; the other two aliases exist in code and should not be relied on.
- Row cap: `int(inp.get("maxResults") or 50)`. An omitted, zero, empty or falsy value becomes 50. The schema only allows integers from 1 to 1,000, and the CLI validates that range before spending.
- A single URL string is accepted and converted to a one-item list.

## Fetch and retry behavior

- One `httpx.AsyncClient` is opened per run with user agent `Mozilla/5.0 (compatible; ApifyDataBot/1.0)`.
- Each URL is fetched with `GET`, `follow_redirects=True` and a 60 second per-request timeout. No proxy, browser, cookie or login is used.
- Up to 3 attempts are made per URL. A response is accepted only when the status is `200` and the body is non-empty after stripping. Other statuses and request exceptions log a warning, then sleep 2, 4 and 6 seconds between attempts (2 seconds after the first failure, 4 after the second, 6 after the third).
- For a JSON response, the Actor tries `json_rows` and falls back to `html_rows` on error. HTML responses go directly to `html_rows`.
- `maxResults` is applied per fetched URL, not to the run total.

## Parsing and relevance filter

`html_rows` collects candidates from JSON-LD blocks and `__NEXT_DATA__` first, then parses HTML product cards and merges them by normalized URL key:

1. JSON-LD (`script[type="application/ld+json"]`): parsed objects become rows with `raw` and optional `description` and `company`, filtered by `looks_relevant`.
2. `__NEXT_DATA__`: the JSON tree is walked for dicts with keys such as `title`, `name`, `url`, `link`, `company_name`, `job_url`, `description`, `displayName` or `extensionName`.
3. HTML cards: an anchor with an `href` must sit inside an ancestor `div` whose class contains `cds-ProductCard-content` and contain an `h3` heading. The heading text is `title`, the first descendant with class `cds-ProductCard-partnerNames` is `company`, and the first descendant with class `cds-CommonCard-metadata` is `card_metadata`. `description` stays `null` on this path and `raw` is not added.

`looks_relevant` accepts a row only when:

- the title is present, at least 2 characters long and not a whole-string match for the navigation noise pattern (log in, sign up, pricing, privacy, terms, cookie, contact us, about us, careers, blog, help, support, documentation, docs, home, login, menu);
- the URL scheme is `http` or `https`;
- the hostname is `coursera.org` or `www.coursera.org`;
- the path matches `/(?:learn|specializations|professional-certificates)/[^/]+/?$` (one slug segment after the route).

Deduplication uses the URL without query string, fragment or trailing slash. It applies within one fetched page only; separate input pages and separate runs can repeat the same item. Duplicate input URLs passed to the bundled CLI are rejected before a run so they are not billed twice.

## Output provenance

After each page is parsed, the Actor sets two extra fields on every pushed row:

- `input_url`: the URL string from `searchUrls` for that iteration.
- `source_url`: `str(response.url)`, the final URL after redirects.

Example: requesting `https://www.coursera.org/courses?query=data%20science` on 2026-12-16 yielded `source_url` `https://www.coursera.org/browse/data-science`, so the requested query and the final browse page remain separate fields.

## Failure semantics

- If a page fails all 3 attempts, `failures` increments and the remaining URLs are still processed. After the loop, if `failures > 0`, the Actor raises `RuntimeError(f"{failures} source page(s) failed; {total} valid records were retained.")`.
- Apify therefore marks the run FAILED even though rows from successful pages remain in the default dataset. Treat that output as partial and do not overwrite a complete prior snapshot automatically.
- A page that answers HTTP 200 with no accepted cards pushes zero rows and does not increment `failures`. The run succeeds with an empty or shorter dataset. Check the log, `source_url` and a small source sample before concluding the catalog is empty.
- There is no `no_results` sentinel row in this Actor.

## Permissions and run defaults

- Actor permission level: `LIMITED_PERMISSIONS`; `runPermissions` requests only `datasets.write`.
- Public Actor metadata on 2026-12-16: Actor ID `ncvXbN4CAaicNc8kV`, latest build `1.0.6` (`NeRUkWoWSQ6aIPfMu`, finished 2026-09-11T06:36:05.761Z), categories `BUSINESS`, `LEAD_GENERATION`, `AUTOMATION`, public and listed.
- `defaultRunOptions` on 2026-12-16: `build: "latest"`, `timeoutSecs: 3600`, `memoryMbytes: 4096`. The local Actor package declares `minMemoryMbytes: 512` and `maxMemoryMbytes: 1024`, so `memory=512` is accepted in the run URL. Pass `memory=512` to keep the start event count at one.
- The bundled CLI sends `timeout=300` and `memory=512` in the run URL, and caps the run with `maxTotalChargeUsd`.

## Pricing on 2026-12-16

The latest pay-per-event pricing started at `2026-08-02T09:42:00.000Z` and has two charge events:

| Event | Free | Bronze | Silver | Gold | When charged |
| --- | --- | --- | --- | --- | --- |
| `apify-actor-start` | `$0.00005` | `$0.000045` | `$0.0000425` | `$0.00004` | Once per run, one event per GB of memory with a minimum of one event |
| `apify-default-dataset-item` | `$0.0025` | `$0.00225` | `$0.002125` | `$0.002` | Per row saved to the default dataset |

The Store page shows the lowest plan price, `from $2.00 / 1,000 results`. The Actor is not billed for Apify platform compute separately on pay-per-event pricing.

## Worst-case Free plan caps at 512 MB

One Actor Start event (`$0.00005`) per run, plus `$0.0025` for every saved row:

| URLs | `maxResults` per URL | Maximum rows | Worst-case cap |
| --- | --- | --- | --- |
| 1 | 3 | 3 | `$0.00755` |
| 1 | 10 | 10 | `$0.02505` |
| 1 | 25 | 25 | `$0.06255` |
| 1 | 100 | 100 | `$0.25005` |
| 1 | 1,000 | 1,000 | `$2.50005` |
| 2 | 3 | 6 | `$0.01505` |
| 2 | 5 | 10 | `$0.02505` |
| 10 | 1,000 | 10,000 | `$25.00005` |

The rows limit is a collection cap, not a dollar budget. Always set `maxTotalChargeUsd` in the run URL query string as well. The bundled CLI sets it to the worst-case estimate by default or to `--max-charge-usd` when supplied.

## Direct API request

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~coursera-courses-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00755&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"searchUrls":["https://www.coursera.org/courses?query=data%20science"],"maxResults":3}'
```

For larger jobs, start an asynchronous run at `POST https://api.apify.com/v2/acts/benthepythondev~coursera-courses-scraper/runs` with the same body and query parameters, then read the run's default dataset. Keep the token in server-side configuration, never in public page code.
