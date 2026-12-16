# Output fields and verified sample rows

Every HTML card pushed by the [Coursera Courses Scraper Apify Actor](https://apify.com/benthepythondev/coursera-courses-scraper) carries ten fields. Optional `raw` appears only when a structured JSON-LD or `__NEXT_DATA__` object is accepted as a row.

## Field reference

| Field | Type | Source | Meaning | Example |
| --- | --- | --- | --- | --- |
| `source` | string | Actor constant | Always `coursera-courses-scraper` | `"coursera-courses-scraper"` |
| `kind` | string | Actor constant | Always `courses` | `"courses"` |
| `index` | integer | Actor counter | One-based extraction order for the fetched page | `1` |
| `title` | string | Card `h3` text, whitespace collapsed and trimmed | Displayed course, specialization or certificate name | `"Google Data Analytics"` |
| `url` | string | Anchor `href`, resolved against the response URL | Absolute Coursera item URL | `"https://www.coursera.org/professional-certificates/google-data-analytics"` |
| `description` | null or string | Structured source description when present; null on HTML cards | Short source description, not a generated summary | `null` |
| `company` | string or null | First `.cds-ProductCard-partnerNames` text in the card | Course provider shown on the card | `"Google"` |
| `card_metadata` | string or null | First `.cds-CommonCard-metadata` text in the card | Single visible label with rating, review abbreviation, level, format and duration as raw text | `"★ 4.8 (182K) · Beginner · Professional Certificate · 6 months"` |
| `input_url` | string | Run loop | URL requested for this page, before redirects | `"https://www.coursera.org/courses?query=data%20science"` |
| `source_url` | string | `response.url` | Final URL answered after redirects | `"https://www.coursera.org/browse/data-science"` |
| `raw` | object (optional) | Structured source object | Full JSON-LD or `__NEXT_DATA__` object when that path produced the row | absent on HTML cards |

## Null and type behavior

- `index` is an integer starting at 1 for each fetched page. It resets for every input URL and excludes duplicate URLs removed within that page.
- `title`, `url`, `input_url` and `source_url` are strings. `company` and `card_metadata` can be `null` when the card does not expose the matching element; in practice the tested cards included both.
- `description` is `null` for every HTML card on the tested pages because the Actor passes `body = None` on that path. Do not treat `card_metadata` as a course description; it is a rating, level, format and duration label.
- `card_metadata` stays exactly as displayed after whitespace cleanup: star glyph, rating number, abbreviated review count in parentheses, middle-dot separators and words such as `Beginner`, `Course`, `Specialization`, `Professional Certificate`, `6 months` or `2-4 hours/week`. The Actor does not parse it into numbers or convert durations.
- `raw` is present only on structured rows. Structured rows may also set `description` and `company` from upstream object fields and may omit `card_metadata`. On 2026-12-16 the tested Coursera pages exposed only HTML card rows.

## Real sample row from public run `DXP2ZPhP8gRte2Pdj`

This is the first row returned by the public example run on 2026-09-11T06:37:57.411Z with build 1.0.6 and input `{"searchUrls":["https://www.coursera.org/courses?query=data%20science"],"maxResults":3}`. It is committed verbatim in `examples/real-sample-output.json`.

```json
{
  "source": "coursera-courses-scraper",
  "kind": "courses",
  "index": 1,
  "title": "Google Data Analytics",
  "url": "https://www.coursera.org/professional-certificates/google-data-analytics",
  "description": null,
  "company": "Google",
  "card_metadata": "★ 4.8 (182K) · Beginner · Professional Certificate · 6 months",
  "input_url": "https://www.coursera.org/courses?query=data%20science",
  "source_url": "https://www.coursera.org/browse/data-science"
}
```

The same run returned two more rows with `maxResults: 3`:

| `index` | `title` | `company` | `url` | `card_metadata` |
| --- | --- | --- | --- | --- |
| 1 | Google Data Analytics | Google | `https://www.coursera.org/professional-certificates/google-data-analytics` | `★ 4.8 (182K) · Beginner · Professional Certificate · 6 months` |
| 2 | Foundations: Data, Data, Everywhere | Google | `https://www.coursera.org/learn/foundations-data` | `★ 4.8 (123K) · Beginner · Course` |
| 3 | IBM Generative AI Engineering | IBM | `https://www.coursera.org/professional-certificates/ibm-generative-ai-engineering` | `★ 4.7 (101K) · Beginner · Professional Certificate · 6 months` |

All three rows carried the same `input_url` and `source_url` shown above.

## Live observations on 2026-12-16

Read directly from public Coursera pages with the Actor's user agent and card mapping:

- `https://www.coursera.org/courses?query=data%20science` answered HTTP 200 at `https://www.coursera.org/browse/data-science` and yielded 4 supported HTML cards. The first was Google Data Analytics, provider Google, `card_metadata` `★ 4.8 (183K) · Beginner · Professional Certificate · 6 months`. The second was Foundations: Data, Data, Everywhere (Google, `★ 4.8 (124K) · Beginner · Course`), the third IBM Generative AI Engineering (IBM, `★ 4.7 (102K) · Beginner · Professional Certificate · 6 months`) and the fourth IBM Data Science (IBM, `★ 4.6 (152K) · Beginner · Professional Certificate · 5 months`).
- `https://www.coursera.org/browse/computer-science` answered HTTP 200 and its first card was Python for Everybody, provider University of Michigan, `★ 4.8 (281K) · Beginner · Specialization`, URL `https://www.coursera.org/specializations/python`.

The stable fields (`title`, `url`, `company`) for Google Data Analytics matched the September sample; only the abbreviated review count in `card_metadata` moved from `182K` to `183K`, and other cards moved by one or two thousand reviews. Treat rating counts as dated observations, not fixed facts. `scripts/verify_source.py --check` confirms the live page still yields supported cards and that stable fields match when the sample item is present, while allowing metadata drift.

## Determinism and ordering

Card order follows the order of anchors in the initial HTML response, with JSON-LD and `__NEXT_DATA__` rows placed first if any are accepted. Coursera can reorder cards or change counts between requests. Keep `source_url` and an observation timestamp alongside any saved dataset, and compare snapshots by `url` rather than by `index`.
