"""Offline tests for the RxNorm Drug Scraper agent skill package."""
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
SKILL_DIR = ROOT / "skills" / "rxnorm-drug-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_rxnorm_drugs.py"
ACTOR_URL = "https://apify.com/benthepythondev/rxnorm-drug-scraper"
SAMPLE = SKILL_DIR / "examples" / "real-sample-output.json"
EXPECTED_FIELDS = {
    "rxcui", "name", "synonym", "term_type", "language",
    "suppress", "umls_cui", "source", "scraped_at",
}

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_rxnorm_drugs as q  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import generate_snapshot  # noqa: E402
import make_sample  # noqa: E402


ROWS = [
    {
        "rxcui": "2047428", "name": "aspirin pack", "synonym": "Pack Syn",
        "term_type": "BPCK", "language": "ENG", "suppress": "N",
        "umls_cui": None, "source": "RxNorm", "scraped_at": "2026-12-16T19:38:53+00:00",
    },
    {
        "rxcui": "904664", "name": "aspirin 325 MG / pravastatin 80 MG pack",
        "synonym": None, "term_type": "GPCK", "language": "ENG",
        "suppress": "N", "umls_cui": None, "source": "RxNorm",
        "scraped_at": "2026-12-16T19:38:53+00:00",
    },
    {
        "rxcui": "103863", "name": "aspirin 150 MG Rectal Suppository",
        "synonym": "ASA 150 MG Rectal Suppository", "term_type": "SCD",
        "language": "ENG", "suppress": "N", "umls_cui": None,
        "source": "RxNorm", "scraped_at": "2026-12-16T19:38:53+00:00",
    },
    {
        "rxcui": "1052416",
        "name": "acetaminophen 250 MG / aspirin 250 MG / caffeine 65 MG Oral Tablet",
        "synonym": "APAP 250 MG / ASA 250 MG / Caffeine 65 MG Oral Tablet",
        "term_type": "SBD", "language": "ENG", "suppress": "N",
        "umls_cui": None, "source": "RxNorm",
        "scraped_at": "2026-12-16T19:38:53+00:00",
    },
]


def run_cli(*args: str, env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT, text=True, capture_output=True, env=env,
    )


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
        self.assertEqual(self.meta.get("name"), "rxnorm-drug-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted colon-space breaks YAML frontmatter")
        for word in ("RxNorm", "medicine", "RxCUI", "Apify", "term types"):
            self.assertIn(word.lower(), desc.lower())

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/rxnorm-api.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "rxnorm-api.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            self.assertNotIn("github.io", text)
            self.assertNotIn("stripe.com", text)
            self.assertNotIn("gumroad", text)
            self.assertNotIn("rapidapi", text.lower())
            self.assertNotIn("paypal", text.lower())
            self.assertNotIn("api.market", text.lower())
            self.assertNotIn("whop.com", text.lower())

    def test_attribution_and_cost(self):
        for needle in (
            ACTOR_URL, "0.002", "0.00005", "0.00605", "2.00005", "maxTotalChargeUsd",
            "164", "1,000", "BPCK", "GPCK", "SBD", "SCD", "umls_cui", "synonym",
            "National Library of Medicine", "public domain", "UMLS",
        ):
            self.assertIn(needle, self.text)

    def test_limits_documented(self):
        for needle in (
            "2047428", "904664", "904668", "RxNorm returned no matching records",
            "RxNorm did not return a usable response after retries.", "HTTP 400",
            "invalid-input", "ASPIRIN", "aspirin 325 MG Oral Tablet",
            "albuterol sulfate", "1,216", "1,000",
        ):
            self.assertIn(needle, self.text)

    def test_readme_and_llms(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for needle in (
            "npx skills add benthepythondev00/rxnorm-drug-scraper-skill",
            ACTOR_URL, "https://mcp.apify.com/?tools=benthepythondev/rxnorm-drug-scraper",
            "National Library of Medicine", "UMLS", "MIT",
        ):
            self.assertIn(needle, readme)
        for needle in (
            "npx skills add", ACTOR_URL, "0.00605", "164", "SCD",
            "maxTotalChargeUsd", "umls_cui", "1,216",
        ):
            self.assertIn(needle, llms)

    def test_references_cover_sources(self):
        inputs = (SKILL_DIR / "references" / "actor-inputs.md").read_text(encoding="utf-8")
        api = (SKILL_DIR / "references" / "rxnorm-api.md").read_text(encoding="utf-8")
        outputs = (SKILL_DIR / "references" / "output-fields.md").read_text(encoding="utf-8")
        for needle in ("maxResults", "invalid-input", "run-failed", "maxTotalChargeUsd", "512"):
            self.assertIn(needle, inputs)
        for needle in ("rxnav.nlm.nih.gov/REST/drugs.json", "conceptGroup", "umlscui",
                       "public domain", "National Library of Medicine", "approximateTerm"):
            self.assertIn(needle, api)
        for needle in ("2047428", "904664", "904668", "1,216", "term_type", "scraped_at"):
            self.assertIn(needle, outputs)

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
            query="aspirin", max_results=3, term_type="", rxcui="",
            name_contains="", require_synonym=False, sort="none",
            max_charge_usd=None, timeout=300, token=None,
            dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_defaults_and_bounds(self):
        self.assertEqual(
            q.build_payload(self.args()),
            {"query": "aspirin", "maxResults": 3},
        )
        self.assertEqual(
            q.build_payload(self.args(query="  metformin  ", max_results=1000)),
            {"query": "metformin", "maxResults": 1000},
        )
        for bad in (
            self.args(query=""),
            self.args(query="   "),
            self.args(max_results=0),
            self.args(max_results=1001),
        ):
            with self.assertRaises(ValueError):
                q.build_payload(bad)

    def test_cost_table_and_cap(self):
        for n, expected in ((3, 0.00605), (10, 0.02005), (100, 0.20005), (1000, 2.00005)):
            payload = {"query": "aspirin", "maxResults": n}
            self.assertAlmostEqual(q.estimate_cost(payload), expected)
            self.assertAlmostEqual(q.cost_cap(payload, None), expected)
        payload = {"query": "aspirin", "maxResults": 3}
        self.assertAlmostEqual(q.cost_cap(payload, 0.5), 0.5)
        with self.assertRaises(ValueError):
            q.cost_cap(payload, 0)
        with self.assertRaises(ValueError):
            q.cost_cap(payload, -1)

    def test_request_url_params(self):
        url = q.request_url(0.00605, 300)
        self.assertIn("run-sync-get-dataset-items", url)
        self.assertIn("timeout=300", url)
        self.assertIn("maxTotalChargeUsd=0.00605", url)
        self.assertIn("memory=512", url)
        self.assertIn("benthepythondev~rxnorm-drug-scraper", url)

    def test_term_type_and_rxcui_parsing(self):
        self.assertEqual(q.parse_term_types("scd, sbd"), ["SCD", "SBD"])
        self.assertEqual(q.parse_term_types(""), [])
        self.assertEqual(q.parse_term_types("bpck,BPck"), ["BPCK"])
        with self.assertRaises(ValueError):
            q.parse_term_types("SCD!")
        self.assertEqual(q.parse_rxcuis("2047428, 904664"), ["2047428", "904664"])
        self.assertEqual(q.parse_rxcuis(""), [])
        with self.assertRaises(ValueError):
            q.parse_rxcuis("abc")
        with self.assertRaises(ValueError):
            q.parse_rxcuis("2047428, x")

    def test_local_filters_and_sort(self):
        self.assertEqual([r["rxcui"] for r in q.local_filters(ROWS, term_types=["SCD"])], ["103863"])
        self.assertEqual([r["rxcui"] for r in q.local_filters(ROWS, rxcuis=["904664"])], ["904664"])
        self.assertEqual(
            [r["rxcui"] for r in q.local_filters(ROWS, name_contains="RECTAL")],
            ["103863"],
        )
        self.assertEqual(
            [r["rxcui"] for r in q.local_filters(ROWS, require_synonym=True)],
            ["2047428", "103863", "1052416"],
        )
        self.assertEqual(
            [r["rxcui"] for r in q.local_filters(ROWS, sort="rxcui")],
            ["103863", "904664", "1052416", "2047428"],
        )
        self.assertEqual(
            [r["rxcui"] for r in q.local_filters(ROWS, sort="name")],
            ["1052416", "103863", "904664", "2047428"],
        )
        self.assertEqual(
            [r["rxcui"] for r in q.local_filters(ROWS, sort="term-type")],
            ["2047428", "904664", "1052416", "103863"],
        )
        with self.assertRaises(ValueError):
            q.local_filters(ROWS, sort="bogus")
        self.assertEqual(q.local_filters(ROWS + [None, "x"]), ROWS)

    def test_dry_run_cli_default(self):
        proc = run_cli("--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "aspirin", "maxResults": 3})
        self.assertAlmostEqual(out["max_total_charge_usd"], 0.00605)
        self.assertAlmostEqual(out["estimated_cost_usd"], 0.00605)
        self.assertEqual(out["memory_mb"], 512)
        self.assertIn("memory=512", out["url"])
        self.assertIn("maxTotalChargeUsd=0.00605", out["url"])

    def test_dry_run_cli_custom_filters(self):
        proc = run_cli(
            "--query", "metformin", "--max-results", "5",
            "--term-type", "scd,sbd", "--rxcui", "1043567,1043574",
            "--name-contains", "MET", "--require-synonym", "--sort", "name",
            "--dry-run",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "metformin", "maxResults": 5})
        self.assertAlmostEqual(out["max_total_charge_usd"], 0.01005)
        lf = out["local_filters"]
        self.assertEqual(lf["term_types"], ["SCD", "SBD"])
        self.assertEqual(lf["rxcuis"], ["1043567", "1043574"])
        self.assertEqual(lf["name_contains"], "MET")
        self.assertTrue(lf["require_synonym"])
        self.assertEqual(lf["sort"], "name")

    def test_dry_run_cli_rejections(self):
        proc = run_cli("--query", "", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("non-empty", proc.stderr)
        proc = run_cli("--max-results", "0", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("between 1 and 1000", proc.stderr)
        proc = run_cli("--max-results", "1001", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        proc = run_cli("--term-type", "SCD!", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        proc = run_cli("--rxcui", "abc", "--dry-run")
        self.assertEqual(proc.returncode, 2)
        proc = run_cli("--sort", "bogus", "--dry-run")
        self.assertEqual(proc.returncode, 2)

    def test_missing_token_live_mode(self):
        env = dict(os.environ)
        env.pop("APIFY_TOKEN", None)
        proc = run_cli("--query", "aspirin", "--max-results", "3", env=env)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("set APIFY_TOKEN or pass --token", proc.stderr)


class SnapshotAndSampleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/rxnorm-drug-scraper")
        self.assertEqual(snap["actor_id"], "q4MqsHNneBacsjR5r")
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(
            snap["mcp_url"],
            "https://mcp.apify.com/?tools=benthepythondev/rxnorm-drug-scraper",
        )
        events = {event["event"]: event for event in snap["pricing_events"]}
        self.assertEqual(events["apify-actor-start"]["prices_usd"]["FREE"], 5e-05)
        self.assertEqual(events["apify-default-dataset-item"]["prices_usd"]["FREE"], 0.002)
        self.assertEqual(events["apify-default-dataset-item"]["prices_usd"]["GOLD"], 0.0016)
        self.assertEqual(events["apify-actor-start"]["prices_usd"]["GOLD"], 4e-05)

    def test_snapshot_helpers(self):
        self.assertEqual(
            generate_snapshot.event_prices({
                "eventTieredPricingUsd": {"FREE": {"tieredEventPriceUsd": 0.002}},
            }),
            {"FREE": 0.002},
        )
        self.assertEqual(
            generate_snapshot.event_prices({"eventPriceUsd": 0.003}),
            {"ALL": 0.003},
        )
        latest = generate_snapshot.latest_pricing({
            "pricingInfos": [
                {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-16T00:00:00Z", "tag": "old"},
                {"pricingModel": "PAY_PER_EVENT", "startedAt": "2026-07-18T00:00:00Z", "tag": "new"},
                {"pricingModel": "FREE", "startedAt": "2026-09-01T00:00:00Z"},
            ],
        })
        self.assertEqual(latest["tag"], "new")

    def test_sample_contract(self):
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(set(sample), EXPECTED_FIELDS)
        self.assertEqual(sample["rxcui"], "2047428")
        self.assertEqual(sample["term_type"], "BPCK")
        self.assertEqual(sample["source"], "RxNorm")
        self.assertIsNone(sample["umls_cui"])
        self.assertTrue(sample["scraped_at"].endswith("+00:00"))

    def test_sample_mapping(self):
        sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
        upstream = {
            "rxcui": "2047428",
            "name": sample["name"],
            "synonym": sample["synonym"],
            "tty": "BPCK",
            "language": "ENG",
            "suppress": "N",
            "umlscui": "",
        }
        mapped = make_sample.map_row(upstream, scraped_at=sample["scraped_at"])
        self.assertEqual(mapped, sample)

    def test_example_inputs(self):
        default = json.loads((SKILL_DIR / "examples" / "input-default.json").read_text(encoding="utf-8"))
        brand = json.loads((SKILL_DIR / "examples" / "input-brand.json").read_text(encoding="utf-8"))
        self.assertEqual(default, {"query": "aspirin", "maxResults": 3})
        self.assertEqual(brand, {"query": "advil", "maxResults": 6})
        for example in (default, brand):
            self.assertTrue(set(example) <= {"query", "maxResults"})
            self.assertIsInstance(example["query"], str)
            self.assertTrue(example["query"].strip())
            self.assertTrue(1 <= example["maxResults"] <= 1000)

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


if __name__ == "__main__":
    unittest.main()
