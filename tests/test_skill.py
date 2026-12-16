"""Offline tests for the Coursera Courses Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "coursera-courses-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_coursera.py"
ACTOR_URL = "https://apify.com/benthepythondev/coursera-courses-scraper"
SAMPLE = SKILL_DIR / "examples" / "real-sample-output.json"
SAMPLE_FIELDS = {
    "source", "kind", "index", "title", "url", "description", "company",
    "card_metadata", "input_url", "source_url",
}

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_coursera as q  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import generate_snapshot  # noqa: E402
import verify_source as v  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "coursera-courses-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted colon-space breaks YAML frontmatter")
        for word in ("Coursera", "catalog", "provider", "Apify", "JSON", "course"):
            self.assertIn(word.lower(), desc.lower())

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/coursera-catalog.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "coursera-catalog.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            for bad in (
                "github.io", "stripe.com", "gumroad", "rapidapi", "paypal",
                "api.market", "whop.com",
            ):
                self.assertNotIn(bad, text.lower(), f"{bad!r} in {path.name}")

    def test_attribution_and_cost(self):
        for needle in (
            ACTOR_URL, "0.0025", "0.00005", "0.00755", "0.06255", "2.50005",
            "maxTotalChargeUsd", "1,000", "datasets.write", "memory=512",
            "Coursera Terms of Use", "not affiliated",
        ):
            self.assertIn(needle, self.text)

    def test_limits_documented(self):
        for needle in (
            "2026-12-16", "2026-09-11", "DXP2ZPhP8gRte2Pdj", "183K", "182K",
            "browse/data-science", "4096", "512", "datasets.write", "HTTP 200",
            "FAILED", "partial", "no offset",
            "cds-ProductCard-content", "__NEXT_DATA__", "1 to 1,000",
        ):
            self.assertIn(needle, self.text)

    def test_readme_and_llms(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for needle in (
            "npx skills add benthepythondev00/coursera-courses-scraper-skill",
            ACTOR_URL,
            "https://mcp.apify.com/?tools=benthepythondev/coursera-courses-scraper",
            "Coursera Terms of Use", "MIT", "DXP2ZPhP8gRte2Pdj", "0.00755",
            "browse/data-science", "183K", "182K", "datasets.write",
        ):
            self.assertIn(needle, readme)
        for needle in (
            "npx skills add", ACTOR_URL, "0.0025", "0.00005", "0.00755",
            "maxTotalChargeUsd", "1 to 1000", "DXP2ZPhP8gRte2Pdj",
            "browse/data-science", "183K", "Coursera Terms of Use",
        ):
            self.assertIn(needle, llms)

    def test_references_cover_sources(self):
        inputs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        outputs = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        catalog = (SKILL_DIR / "references" / "coursera-catalog.md").read_text(encoding="utf-8")
        for needle in (
            "searchUrls", "maxResults", "cds-ProductCard-content", "datasets.write",
            "3 attempts", "maxTotalChargeUsd", "memory=512", "4096", "0.0025",
            "0.00005", "2.50005", "failures", "no `no_results` sentinel row",
            "datasets.write", "25", "1000",
        ):
            self.assertIn(needle, inputs)
        for needle in (
            "DXP2ZPhP8gRte2Pdj", "182K", "183K", "card_metadata", "raw", "null",
            "cds-ProductCard-partnerNames", "cds-CommonCard-metadata",
            "281K", "input_url", "source_url",
        ):
            self.assertIn(needle, outputs)
        for needle in (
            "browse/data-science", "cds-ProductCard-content", "__NEXT_DATA__",
            "robots.txt", "Terms of Use", "not affiliated", "HTTP 200",
            "DXP2ZPhP8gRte2Pdj", "182K",
        ):
            self.assertIn(needle, catalog)

    def test_no_placeholders(self):
        for path in SKILL_DIR.rglob("*"):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("TODO", "TBD", "FIXME", "lorem ipsum"):
                self.assertNotIn(bad, text, f"{bad} in {path.name}")
        self.assertNotIn("example.com", self.text)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            urls=None, max_results=3, max_charge_usd=None, timeout=300,
            token=None, dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_defaults_and_bounds(self):
        self.assertEqual(
            q.build_payload(self.args()),
            {"searchUrls": [q.DEFAULT_URL], "maxResults": 3},
        )
        self.assertEqual(
            q.build_payload(self.args(
                urls=["https://www.coursera.org/browse/computer-science"],
                max_results=1000,
            )),
            {"searchUrls": ["https://www.coursera.org/browse/computer-science"], "maxResults": 1000},
        )
        for bad in (
            self.args(max_results=0),
            self.args(max_results=1001),
            self.args(urls=["https://example.com/foo"]),
            self.args(urls=["ftp://www.coursera.org/browse/data-science"]),
            self.args(urls=["https://www.coursera.org"]),
            self.args(urls=["https://www.coursera.org/browse/data-science",
                            "https://www.coursera.org/browse/data-science"]),
            self.args(urls=[""]),
        ):
            with self.assertRaises(ValueError):
                q.build_payload(bad)

    def test_cost_table_and_cap(self):
        for n, expected in ((3, 0.00755), (10, 0.02505), (25, 0.06255),
                            (100, 0.25005), (1000, 2.50005)):
            payload = {"searchUrls": [q.DEFAULT_URL], "maxResults": n}
            self.assertAlmostEqual(q.estimate_cost(payload), expected)
            self.assertAlmostEqual(q.cost_cap(payload, None), expected)
        two = {"searchUrls": ["https://www.coursera.org/browse/a",
                              "https://www.coursera.org/browse/b"], "maxResults": 5}
        self.assertEqual(q.estimate_rows(two), 10)
        self.assertAlmostEqual(q.estimate_cost(two), 0.02505)
        self.assertAlmostEqual(q.cost_cap(two, 0.5), 0.5)
        with self.assertRaises(ValueError):
            q.cost_cap(two, 0)
        with self.assertRaises(ValueError):
            q.cost_cap(two, -1)

    def test_request_url_params(self):
        url = q.request_url(0.00755, 300)
        self.assertIn("run-sync-get-dataset-items", url)
        self.assertIn("timeout=300", url)
        self.assertIn("maxTotalChargeUsd=0.00755", url)
        self.assertIn("memory=512", url)
        self.assertIn("benthepythondev~coursera-courses-scraper", url)

    def test_dry_run_cli_default(self):
        proc = run_cli("--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {
            "searchUrls": ["https://www.coursera.org/courses?query=data%20science"],
            "maxResults": 3,
        })
        self.assertEqual(out["estimated_rows"], 3)
        self.assertAlmostEqual(out["max_total_charge_usd"], 0.00755)
        self.assertAlmostEqual(out["estimated_cost_usd"], 0.00755)
        self.assertEqual(out["memory_mb"], 512)
        self.assertEqual(out["warnings"], [])
        self.assertEqual(len(out["notes"]), 1)
        self.assertIn("redirect", out["notes"][0])
        self.assertIn("maxTotalChargeUsd=0.00755", out["url"])

    def test_dry_run_cli_multiple_urls(self):
        proc = run_cli(
            "--url", "https://www.coursera.org/browse/computer-science",
            "--url", "https://www.coursera.org/browse/business",
            "--max-results", "5", "--dry-run",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {
            "searchUrls": [
                "https://www.coursera.org/browse/computer-science",
                "https://www.coursera.org/browse/business",
            ],
            "maxResults": 5,
        })
        self.assertEqual(out["estimated_rows"], 10)
        self.assertAlmostEqual(out["max_total_charge_usd"], 0.02505)
        self.assertEqual(out["notes"], [])

    def test_dry_run_cli_rejections(self):
        for args, needle in (
            (("--max-results", "0", "--dry-run"), "between 1 and 1000"),
            (("--max-results", "1001", "--dry-run"), "between 1 and 1000"),
            (("--url", "https://example.com/x", "--dry-run"), "coursera.org"),
            (("--url", "https://www.coursera.org", "--dry-run"), "catalog path"),
            (("--url", "https://www.coursera.org/browse/data-science",
              "--url", "https://www.coursera.org/browse/data-science", "--dry-run"),
             "duplicate --url"),
            (("--max-charge-usd", "0", "--dry-run"), "greater than 0"),
        ):
            proc = run_cli(*args)
            self.assertEqual(proc.returncode, 2, f"{args}: {proc.stdout} {proc.stderr}")
            self.assertIn(needle, proc.stderr, f"{args}")

    def test_missing_token_live_mode(self):
        env = dict(os.environ)
        env.pop("APIFY_TOKEN", None)
        proc = run_cli("--max-results", "3", env=env)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("set APIFY_TOKEN or pass --token", proc.stderr)


class SnapshotAndSourceTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/coursera-courses-scraper")
        self.assertEqual(snap["actor_id"], "ncvXbN4CAaicNc8kV")
        self.assertEqual(snap["title"], "Coursera Courses Scraper - Online Course Data")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(
            snap["mcp_url"],
            "https://mcp.apify.com/?tools=benthepythondev/coursera-courses-scraper",
        )
        events = {event["event"]: event for event in snap["pricing_events"]}
        self.assertEqual(events["apify-actor-start"]["prices_usd"]["FREE"], 5e-05)
        self.assertEqual(events["apify-default-dataset-item"]["prices_usd"]["FREE"], 0.0025)
        self.assertEqual(events["apify-default-dataset-item"]["prices_usd"]["GOLD"], 0.002)
        self.assertEqual(events["apify-actor-start"]["prices_usd"]["GOLD"], 4e-05)
        self.assertEqual(snap["default_run_options"], {"memory_mbytes": 4096, "timeout_secs": 3600})
        self.assertEqual({r["event"]: r["title"] for r in snap["pricing_events"]}, {
            "apify-actor-start": "Actor Start", "apify-default-dataset-item": "result",
        })

    def test_snapshot_helpers(self):
        self.assertEqual(
            generate_snapshot.event_prices({
                "eventTieredPricingUsd": {"FREE": {"tieredEventPriceUsd": 0.0025}},
            }),
            {"FREE": 0.0025},
        )
        self.assertEqual(
            generate_snapshot.event_prices({"eventPriceUsd": 0.003}),
            {"ALL": 0.003},
        )
        latest = generate_snapshot.latest_pricing({
            "pricingInfos": [
                {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-16T00:00:00Z", "tag": "old"},
                {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-08-02T00:00:00Z", "tag": "new"},
                {"pricingModel": "FREE", "startedAt": "2026-09-01T00:00:00Z"},
            ],
        })
        self.assertEqual(latest["tag"], "new")

    def test_sample_contract(self):
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(set(sample), SAMPLE_FIELDS)
        self.assertEqual(sample["source"], "coursera-courses-scraper")
        self.assertEqual(sample["kind"], "courses")
        self.assertEqual(sample["index"], 1)
        self.assertEqual(sample["title"], "Google Data Analytics")
        self.assertEqual(
            sample["url"],
            "https://www.coursera.org/professional-certificates/google-data-analytics",
        )
        self.assertIsNone(sample["description"])
        self.assertEqual(sample["company"], "Google")
        self.assertEqual(
            sample["card_metadata"],
            "★ 4.8 (182K) · Beginner · Professional Certificate · 6 months",
        )
        self.assertEqual(sample["input_url"], q.DEFAULT_URL)
        self.assertEqual(sample["source_url"], "https://www.coursera.org/browse/data-science")
        self.assertEqual(v.validate_sample(sample), [])

    def test_sample_validation_errors(self):
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
        for key, value in (
            ("source", "other"),
            ("kind", "other"),
            ("index", 0),
            ("title", ""),
            ("url", "https://example.com/learn/x"),
            ("description", "not null"),
            ("company", None),
            ("card_metadata", None),
            ("input_url", "https://www.coursera.org/browse/data-science"),
            ("source_url", "https://www.coursera.org/courses"),
        ):
            broken = dict(sample)
            broken[key] = value
            self.assertTrue(v.validate_sample(broken), f"{key} mutation should fail")

    def test_verify_parser_fixture(self):
        html = """
        <html><body>
          <a href="/learn/faq-link"><h3>FAQ link</h3></a>
          <div class="cds-ProductCard-content">
            <p class="cds-ProductCard-partnerNames">Google</p>
            <a href="/professional-certificates/google-data-analytics">
              <h3 class="cds-CommonCard-title">Google Data Analytics</h3>
            </a>
            <div class="cds-CommonCard-metadata">★ 4.8 (183K) · Beginner · Professional Certificate · 6 months</div>
          </div>
          <div class="cds-ProductCard-content">
            <p class="cds-ProductCard-partnerNames">IBM</p>
            <a href="/learn/foundations-data"><h3>Foundations: Data, Data, Everywhere</h3></a>
            <div class="cds-CommonCard-metadata">★ 4.8 (124K) · Beginner · Course</div>
          </div>
          <div class="cds-ProductCard-content">
            <a href="https://example.com/learn/outside"><h3>External</h3></a>
          </div>
          <div class="cds-ProductCard-content">
            <a href="/browse/data-science"><h3>Browse link</h3></a>
          </div>
          <div class="cds-ProductCard-content">
            <a href="/learn/foundations-data"><h3>Duplicate</h3></a>
          </div>
        </body></html>
        """
        rows = v.extract_cards(html, "https://www.coursera.org/browse/data-science", None)
        self.assertEqual([r["title"] for r in rows], [
            "Google Data Analytics", "Foundations: Data, Data, Everywhere",
        ])
        self.assertEqual(rows[0]["index"], 1)
        self.assertEqual(rows[0]["company"], "Google")
        self.assertEqual(rows[0]["url"],
                         "https://www.coursera.org/professional-certificates/google-data-analytics")
        self.assertIsNone(rows[0]["description"])
        self.assertIn("183K", rows[0]["card_metadata"])
        self.assertEqual(rows[1]["index"], 2)
        self.assertEqual(rows[1]["company"], "IBM")
        rows_limited = v.extract_cards(html, "https://www.coursera.org/browse/data-science", 1)
        self.assertEqual(len(rows_limited), 1)
        self.assertEqual(
            v.extract_cards("<div class='x'>none</div>", "https://www.coursera.org/", None), []
        )

    def test_verify_parser_missing_optional_fields(self):
        html = """
        <div class="cds-ProductCard-content">
          <a href="/learn/no-provider"><h3>No Provider</h3></a>
        </div>
        """
        rows = v.extract_cards(html, "https://www.coursera.org/browse/data-science", None)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["company"])
        self.assertIsNone(rows[0]["card_metadata"])
        self.assertIsNone(rows[0]["description"])

    def test_example_inputs(self):
        default = json.loads((SKILL_DIR / "examples" / "input-default.json").read_text(encoding="utf-8"))
        browse = json.loads((SKILL_DIR / "examples" / "input-browse.json").read_text(encoding="utf-8"))
        self.assertEqual(default, {
            "searchUrls": ["https://www.coursera.org/courses?query=data%20science"],
            "maxResults": 3,
        })
        self.assertEqual(browse, {
            "searchUrls": ["https://www.coursera.org/browse/computer-science"],
            "maxResults": 5,
        })
        for example in (default, browse):
            self.assertEqual(set(example), {"searchUrls", "maxResults"})
            self.assertTrue(1 <= example["maxResults"] <= 1000)
            for url in example["searchUrls"]:
                self.assertIn(url, q.validate_url(url))

    def test_no_prohibited_links_in_bundle(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for bad in (
                "github.io", "stripe.com", "gumroad.com", "rapidapi.com",
                "paypal.com", "api.market", "whop.com",
            ):
                self.assertNotIn(bad, text, f"prohibited link {bad!r} in {path.relative_to(ROOT)}")


def run_cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT, text=True, capture_output=True, env=env,
    )


if __name__ == "__main__":
    unittest.main()
