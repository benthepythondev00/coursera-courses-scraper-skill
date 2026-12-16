# Coursera Courses Scraper: Agent Skill (SKILL.md) for coding agents

Coursera Courses Scraper is an Apify Actor that exports public Coursera catalog cards and returns structured JSON rows with course title, catalog URL, provider, the visible rating/level/format/duration label and redirect provenance. This repository packages it as a portable agent skill (`skills/coursera-courses-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can build course shortlists, compare provider coverage and snapshot online-learning catalogs without writing an HTTP parser for Coursera pages.

The skill explains when to use the Actor, which input keys it reads, what a paid run costs and how to cap it, and which behaviors were verified against live Coursera pages and the public Actor metadata on 2026-12-16. The bundled Python script uses only the standard library, validates Coursera URLs and row limits, computes the worst-case cap across input URLs, prints the exact request with `--dry-run`, calls the Apify REST API and can write rows to a file.

## Install

```bash
npx skills add benthepythondev00/coursera-courses-scraper-skill --skill coursera-courses-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token, and Coursera catalog pages need no account, key or login.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/coursera-courses-scraper/scripts/query_coursera.py --max-results 3
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/coursera-courses-scraper/scripts/query_coursera.py --dry-run
```

Scrape another public page or several pages under one cap:

```bash
python3 skills/coursera-courses-scraper/scripts/query_coursera.py \
  --url https://www.coursera.org/browse/computer-science --max-results 5

python3 skills/coursera-courses-scraper/scripts/query_coursera.py \
  --url https://www.coursera.org/browse/computer-science \
  --url https://www.coursera.org/browse/business \
  --max-results 5 --output courses.json
```

The Actor is billed at `$0.0025` per saved row plus a `$0.00005` Actor Start event on the Apify Free plan at 512 MB (`$2.50` per 1,000 results; paid plans go lower, to `$0.002` per row on Gold). `maxResults` applies per input URL, so the worst-case cap is `URL count * maxResults * $0.0025 + $0.00005`: `$0.00755` for one URL with 3 results, `$0.02505` for 10 rows, `$0.06255` for 25 rows and `$2.50005` for 1,000 rows. State the estimate before the first paid run and keep `maxTotalChargeUsd` in the run URL query string.

## What is inside

| File | Contents |
| --- | --- |
| [skills/coursera-courses-scraper/SKILL.md](skills/coursera-courses-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/coursera-courses-scraper/scripts/query_coursera.py](skills/coursera-courses-scraper/scripts/query_coursera.py) | Standard-library CLI: validates Coursera hosts and per-URL limits, rejects duplicate URLs, estimates cost, enforces a charge cap, calls the Apify REST API and writes JSON rows. |
| [skills/coursera-courses-scraper/references/actor-inputs.md](skills/coursera-courses-scraper/references/actor-inputs.md) | Input keys, schema defaults, source fallbacks, fetch and retry behavior, failure semantics, permissions, memory and tiered cost caps. |
| [skills/coursera-courses-scraper/references/output-fields.md](skills/coursera-courses-scraper/references/output-fields.md) | Every output field with its card role, the real sample row, live probes and null behavior. |
| [skills/coursera-courses-scraper/references/coursera-catalog.md](skills/coursera-courses-scraper/references/coursera-catalog.md) | Coursera catalog routes, redirects, card markup, structured blocks, rights and dated live probes. |
| [skills/coursera-courses-scraper/examples/input-default.json](skills/coursera-courses-scraper/examples/input-default.json) | Runnable Actor input matching the public example Task (`maxResults: 3`). |
| [skills/coursera-courses-scraper/examples/input-browse.json](skills/coursera-courses-scraper/examples/input-browse.json) | Computer-science browse input with `maxResults: 5`. |
| [skills/coursera-courses-scraper/examples/real-sample-output.json](skills/coursera-courses-scraper/examples/real-sample-output.json) | First row returned by public Actor run `DXP2ZPhP8gRte2Pdj` on 2026-09-11. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Actor API, including tiered prices and default run options, and fails on drift with `--check`. |
| [scripts/verify_source.py](scripts/verify_source.py) | Standard-library parser of the live Coursera HTML cards; `--check` validates the committed sample and confirms the live page still yields supported cards. |
| [tests/test_skill.py](tests/test_skill.py) | Offline tests for frontmatter, prose hygiene, documented limits, CLI validation and dry runs, cost caps, snapshot contract, sample mapping, card parser fixtures and prohibited links. |

## Data source and limits

The Actor reads public Coursera catalog pages at `https://www.coursera.org/` over plain HTTP with user agent `Mozilla/5.0 (compatible; ApifyDataBot/1.0)`. The Actor runs with limited permissions and requests only `datasets.write`. It does not log in, enter enrolled course content, run JavaScript, scroll, paginate or fetch individual course pages.

Behaviors worth knowing before you rely on a result:

- **Search URLs can redirect.** On 2026-12-16, `https://www.coursera.org/courses?query=data%20science` answered HTTP 200 at `https://www.coursera.org/browse/data-science`, and the page yielded 4 supported cards. Query filters may not survive a redirect; check `source_url` before calling an export a filtered search.
- **`description` is null on HTML cards and metadata is raw text.** The visible label such as `★ 4.8 (183K) · Beginner · Professional Certificate · 6 months` goes to `card_metadata`, while the provider goes to `company`. The sample row from 2026-09-11 has the same card at `182K` reviews; rating labels drift between observations.
- **`maxResults` applies per URL and never paginates.** Schema default 25, prefill 10, allowed range 1 to 1,000; the bundled CLI defaults to 3. Two URLs with 3 results can save six rows. There is no offset or cursor input.
- **Only initial-response item cards count.** An anchor must sit inside `div.cds-ProductCard-content` with an `h3` heading, and the URL must be on `coursera.org` or `www.coursera.org` with a single-segment `/learn/`, `/specializations/` or `/professional-certificates/` path. FAQ and promotional links are ignored.
- **Duplicate URLs are removed within one page only.** Separate input pages and separate runs can repeat an item; deduplicate by `url` in your own pipeline.
- **A failed page fails the run, but earlier rows remain.** Each URL is tried up to 3 times with a 60 second request timeout and 2, 4 and 6 second sleeps. If any page still fails, the run is marked FAILED even though rows from successful pages stay in the dataset. Treat that dataset as partial data.
- **An empty fetched page is not an error.** HTTP 200 with no accepted cards pushes zero rows and succeeds. Check the log, final `source_url` and a small source sample before concluding the catalog is empty.
- **Memory changes the start event count.** The live default run option lists 4096 MB. Actor Start bills one event per GB with a minimum of one, so pass `memory=512` to keep the start charge at one `$0.00005` event; the bundled CLI does this.
- **Public Actor state on 2026-12-16.** Actor ID `ncvXbN4CAaicNc8kV`, latest build 1.0.6 (2026-09-11), categories Business, Lead generation and Automation, 149 total runs, 2 total users and 29 SUCCEEDED public runs with 0 failed, timed-out or aborted in the last 30 days.
- **Structured blocks are optional.** JSON-LD and `__NEXT_DATA__` objects can produce rows with `raw` and a non-null `description`, but the tested Coursera pages exposed only FAQ and breadcrumb JSON-LD and returned HTML card rows without `raw`.

## Rights and attribution

Coursera catalog pages are public web pages. Review the [Coursera Terms of Use](https://www.coursera.org/about/terms) and `https://www.coursera.org/robots.txt`, use a modest request volume and keep source URLs with any export. Course titles, provider names and labels belong to Coursera and the named providers. This repository and the Actor are independent tools and are not affiliated with, sponsored by or endorsed by Coursera.

The skill package is an independent wrapper maintained by `benthepythondev`. Preserve attribution and source URLs when redistributing rows. Catalog snapshots are not proof of accreditation, job-placement outcomes, current pricing, enrollment availability or access to paid learning material; check the linked Coursera page before a training decision.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
python3 scripts/verify_source.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Actor API and confirms the committed metadata still matches the live Actor. `verify_source.py --check` calls the live Coursera data-science page, confirms the redirect and card structure, validates the committed sample fields and allows rating-label drift while requiring stable fields to match when the sample item is present.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/coursera-courses-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/coursera-courses-scraper
- Markdown twin: https://apify.com/benthepythondev/coursera-courses-scraper.md
- Public example Task: https://apify.com/benthepythondev/coursera-courses-scraper/examples/coursera-courses

Related Apify Actor: [edX Courses Scraper](https://apify.com/benthepythondev/edx-courses-scraper).

## License

MIT for the skill package and scripts. Coursera catalog data belongs to Coursera and the named course providers and is subject to their terms linked above.
