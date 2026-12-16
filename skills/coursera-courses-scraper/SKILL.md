---
name: coursera-courses-scraper
description: Export public Coursera catalog cards through the Coursera Courses Scraper Apify Actor and return structured JSON rows with course title, catalog URL, provider, visible rating/level/format/duration label and redirect provenance. Use for Coursera course research, provider coverage comparisons, online-learning catalog snapshots and course shortlists across /learn, /specializations and /professional-certificates pages, with fields source, kind, index, title, company, url, description, card_metadata, input_url and source_url.
---

# Coursera Courses Scraper

## What this skill does

Coursera Courses Scraper returns one JSON row per public Coursera catalog card through the [Coursera Courses Scraper Apify Actor](https://apify.com/benthepythondev/coursera-courses-scraper). Each row carries the card `title`, catalog `url`, provider `company`, the visible `card_metadata` label (rating, level, format, duration), extraction `index` and both requested and final URLs. It is built for course shortlists, provider coverage review and online-learning catalog snapshots from public HTML, with no Coursera login and no enrolled course content.

Every HTML card row carries `source: "coursera-courses-scraper"`, `kind: "courses"`, `index`, `title`, `url`, `description`, `company`, `card_metadata`, `input_url` and `source_url`. On 2026-12-16 the input `https://www.coursera.org/courses?query=data%20science` redirected to `https://www.coursera.org/browse/data-science` and returned four HTML cards; the first was Google Data Analytics with provider Google and label `★ 4.8 (183K) · Beginner · Professional Certificate · 6 months`. The committed sample row comes from public run `DXP2ZPhP8gRte2Pdj` on 2026-09-11, where that same card showed `182K`. Read the verified limits below before treating an export as complete or current.

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `source` | string | Always `coursera-courses-scraper` | `"coursera-courses-scraper"` |
| `kind` | string | Always `courses` | `"courses"` |
| `index` | integer | One-based extraction order for that page | `1` |
| `title` | string | Card heading text | `"Google Data Analytics"` |
| `url` | string | Absolute Coursera item URL | `"https://www.coursera.org/professional-certificates/google-data-analytics"` |
| `description` | null or string | Standalone card description; null on current HTML cards | `null` |
| `company` | string or null | Course provider from the card | `"Google"` |
| `card_metadata` | string or null | Single visible rating, level, format and duration label as source text | `"★ 4.8 (182K) · Beginner · Professional Certificate · 6 months"` |
| `input_url` | string | Requested URL before redirects | `"https://www.coursera.org/courses?query=data%20science"` |
| `source_url` | string | Final URL actually fetched | `"https://www.coursera.org/browse/data-science"` |
| `raw` | object (optional) | Source object when a structured JSON-LD or `__NEXT_DATA__` row is accepted | absent on current HTML cards |

Current Coursera catalog pages return HTML card rows, so `description` is `null` and `raw` is absent. JSON-LD blocks on the tested data-science page were FAQPage and BreadcrumbList, which do not produce accepted item rows. Full mapping and null behavior are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/coursera-courses-scraper-skill --skill coursera-courses-scraper -y
```

3. Or connect to the Actor through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/coursera-courses-scraper`

No Coursera account, API key or login exists to set. The Actor reads public catalog pages over plain HTTP with the user agent `Mozilla/5.0 (compatible; ApifyDataBot/1.0)`.

## Cost rule

The Actor charges `$0.0025` per row saved on the Apify Free plan (`$2.50` per 1,000 results) plus a `$0.00005` Actor Start event at 512 MB memory. Paid plans pay less per row: `$0.00225` on Bronze, `$0.002125` on Silver and `$0.002` on Gold, with start events of `$0.000045`, `$0.0000425` and `$0.00004`. The Store page shows the lowest plan price, from `$2.00` per 1,000 results.

`maxResults` applies **per input URL**, not across the run. The worst-case Free plan cost is `URL count * maxResults * $0.0025 + $0.00005`: `$0.00755` for one URL with 3 results, `$0.01505` for two URLs with 3 each, `$0.02505` for one URL with 10, `$0.06255` for 25, `$0.25005` for 100 and `$2.50005` for 1,000. Ten URLs with 1,000 each could bill `$25.00005`. State the worst-case estimate before the first paid run and set `maxTotalChargeUsd` in the run URL query string. The bundled CLI computes the cap automatically.

## Verified limits and traps

These behaviors were verified from the Actor source, the public Apify Actor metadata, a public run and live Coursera reads on 2026-12-16:

1. **Search URLs can redirect.** `https://www.coursera.org/courses?query=data%20science` answered HTTP 200 at `https://www.coursera.org/browse/data-science` on 2026-12-16. Query filters may not survive a source redirect, so inspect `source_url` before calling an export a filtered search.
2. **`maxResults` is per URL and never paginates.** Schema default is 25, prefill is 10, allowed range is 1 to 1,000. The Actor source falls back to 50 when the key is missing or falsy. Two URLs with `maxResults: 3` can save six rows. The Actor has no offset, page or cursor input.
3. **Only the initial HTTP response is parsed.** There is no JavaScript rendering, scrolling, pagination or individual course page fetch. A short export can reflect the cards delivered in the response, and increasing `maxResults` cannot expose cards that were not in that document.
4. **Only item cards on Coursera hosts are accepted.** A row needs an `http` or `https` URL on `coursera.org` or `www.coursera.org` whose path matches `/(learn|specializations|professional-certificates)/<slug>`. FAQ and promotional links outside `div.cds-ProductCard-content` are ignored, and duplicate item URLs are removed within a fetched page only.
5. **`description` is null on HTML cards and metadata stays raw.** The visible card label is stored in `card_metadata`, not `description`. The Actor does not turn `183K` into an exact review count, infer a price from a badge, or treat `6 months` as a guaranteed completion time. Labels drift: the same Google Data Analytics card showed `182K` in the 2026-09-11 sample and `183K` on 2026-12-16.
6. **Real sample output is from a public run.** Public run `DXP2ZPhP8gRte2Pdj` (build 1.0.6, finished 2026-09-11T06:37:57.411Z, input `maxResults: 3`) returned three rows: Google Data Analytics, Foundations: Data, Data, Everywhere and IBM Generative AI Engineering. The sample row is committed in `examples/real-sample-output.json`; the same Task is at [the Coursera example Task](https://apify.com/benthepythondev/coursera-courses-scraper/examples/coursera-courses).
7. **A failed URL fails the whole run, but keeps earlier rows.** Each URL is requested up to three times with a 60 second timeout and 2, 4 and 6 second sleeps after failures. After all URLs, if any page failed the Actor raises an error, so the run is marked FAILED even when earlier pages pushed valid rows. Treat that dataset as partial data.
8. **An empty fetched page is not a failure.** A page that answers HTTP 200 with no supported cards pushes zero rows and the run succeeds. That does not prove the catalog is empty; check the log, final `source_url` and a small source sample.
9. **Live Actor state on 2026-12-16.** Actor ID `ncvXbN4CAaicNc8kV`, latest build 1.0.6, categories Business, Lead generation and Automation, limited permissions requesting only `datasets.write`, 149 total runs, 2 total users, and 29 SUCCEEDED public runs with 0 failed, timed-out or aborted in the last 30 days. It uses plain HTTP, no proxy and no browser.
10. **Memory affects the start event count.** The live default run option lists 4096 MB. Actor Start is billed once per GB with a minimum of one event, so pass `memory=512` (the Actor package minimum) to keep the start charge at one `$0.00005` event, as the bundled CLI does.
11. **Structured rows are optional and currently unused.** The parser also checks JSON-LD and `__NEXT_DATA__` objects with the same URL filter; such rows could include `raw` and a non-null `description` and omit `card_metadata`. On the tested pages these blocks held FAQ and breadcrumb data, not course items.
12. **Use public data within Coursera's rules.** The Actor reads public catalog pages only and does not enter enrolled content. Respect the [Coursera Terms of Use](https://www.coursera.org/about/terms) and `robots.txt`, keep the source URLs with any export, and check the linked course page before a training decision. The Actor output is a snapshot, not proof of accreditation, availability, pricing or job outcomes.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/coursera-courses-scraper/scripts/query_coursera.py --max-results 3
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/coursera-courses-scraper/scripts/query_coursera.py --dry-run
```

Scrape another public catalog page or several pages under one cap:

```bash
python3 skills/coursera-courses-scraper/scripts/query_coursera.py \
  --url https://www.coursera.org/browse/computer-science --max-results 5

python3 skills/coursera-courses-scraper/scripts/query_coursera.py \
  --url https://www.coursera.org/browse/computer-science \
  --url https://www.coursera.org/browse/business \
  --max-results 5 --output courses.json
```

Useful flags: `--url` (repeatable, Coursera hosts only), `--max-results` (1 to 1,000 per URL, default 3), `--max-charge-usd`, `--timeout 300`, `--output rows.json`, `--token ...`, `--dry-run`. The live computer-science browse page answered HTTP 200 on 2026-12-16 and its first card was Python for Everybody from University of Michigan with label `★ 4.8 (281K) · Beginner · Specialization`. Run `--help` for the full flag list.

## Actor inputs

The Actor reads two optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `searchUrls` | array of strings | `["https://www.coursera.org/courses?query=data%20science"]` | Public Coursera catalog, search or browse page URLs. A single string is accepted by the source. |
| `maxResults` | integer | `25` in schema, `3` in the bundled CLI | 1 to 1,000 rows **per URL**; limits results pushed for each fetched page. |

The Actor source also accepts `urls` or `startUrls` when `searchUrls` is absent, but those aliases are not in the published schema; use `searchUrls`.

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~coursera-courses-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00755&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"searchUrls":["https://www.coursera.org/courses?query=data%20science"],"maxResults":3}'
```

`maxTotalChargeUsd`, `memory` and `timeout` belong in the URL query string, never the JSON body. See [references/coursera-catalog.md](references/coursera-catalog.md) for the page routes, redirect behavior, card selectors, structured blocks and dated live probes.

## Workflow

1. Pick the public Coursera page for the question: a `/browse/<category>` page, a `/courses?query=...` search URL or a `/search?query=...` URL. Prefer the final browse URL when you know it, so `input_url` and `source_url` match.
2. Set `maxResults` per URL and compute the worst-case cap `URL count * maxResults * $0.0025 + $0.00005`. State the estimate before the first paid run.
3. Run with `--dry-run`, then run live with the cap set.
4. Keep `url`, `title`, `company`, `card_metadata`, `source_url` and the run or dataset ID. Parse rating, level, format or duration from `card_metadata` in your own code only if you need structured values, and label them as source text.
5. Deduplicate across pages and runs by `url`; the Actor only deduplicates within one fetched page. Compare snapshots by `url` and save the observation time in your destination.
6. For recurring collection, save the input in an Apify Task and add a Schedule. Compare by source URL before alerting, and replace a prior snapshot only after checking that a multi-page run did not fail partially.
7. Before a training purchase, recommendation or compliance claim, open the linked Coursera course page and confirm current details. The Actor returns public catalog snapshots, not accreditation or enrollment status.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, schema defaults, source fallbacks, fetch and retry behavior, failure semantics, permissions, memory and tiered cost caps.
- [references/output-fields.md](references/output-fields.md): every output field, upstream card roles, the real sample row, live probes and null behavior.
- [references/coursera-catalog.md](references/coursera-catalog.md): Coursera catalog routes, redirects, card markup, structured blocks, rights and dated live probes.
- [examples/input-default.json](examples/input-default.json): runnable Actor input matching the public example Task.
- [examples/input-browse.json](examples/input-browse.json): computer-science browse input with five results.
- [examples/real-sample-output.json](examples/real-sample-output.json): first row from public Actor run `DXP2ZPhP8gRte2Pdj`.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [Coursera Courses Scraper on Apify](https://apify.com/benthepythondev/coursera-courses-scraper). Related Apify Actor: [edX Courses Scraper](https://apify.com/benthepythondev/edx-courses-scraper).

Coursera catalog data comes from public pages at [coursera.org](https://www.coursera.org/). Coursera and course provider names are trademarks of their respective owners. This skill and the Actor are independent tools and are not affiliated with, sponsored by or endorsed by Coursera.
