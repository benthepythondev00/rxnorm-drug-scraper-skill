#!/usr/bin/env python3
"""Rebuild or check the sample row from the public RxNorm drugs endpoint."""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "skills" / "rxnorm-drug-scraper" / "examples" / "real-sample-output.json"
CORE_FIELDS = (
    "rxcui", "name", "synonym", "term_type",
    "language", "suppress", "umls_cui", "source",
)
ENDPOINT = "https://rxnav.nlm.nih.gov/REST/drugs.json"


def clean(value):
    if value is None:
        return None
    if isinstance(value, (dict, list, bool, int, float)):
        return value
    text = html.unescape(str(value))
    if "<" in text and ">" in text:
        text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.replace("\u00a0", " ").split()) or None


def map_row(item: dict, scraped_at: str | None = None) -> dict:
    return {
        "rxcui": clean(item.get("rxcui")),
        "name": clean(item.get("name")),
        "synonym": clean(item.get("synonym")),
        "term_type": clean(item.get("tty")),
        "language": clean(item.get("language")),
        "suppress": clean(item.get("suppress")),
        "umls_cui": clean(item.get("umlscui")),
        "source": "RxNorm",
        "scraped_at": scraped_at or datetime.now(timezone.utc).isoformat(),
    }


def fetch_rows(query: str = "aspirin") -> list[dict]:
    url = ENDPOINT + "?" + urllib.parse.urlencode({"name": query})
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "benthepythondev Apify Actor/1.0 (+https://apify.com/benthepythondev)",
            "X-IE-Probe": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    rows = []
    for group in (data.get("drugGroup") or {}).get("conceptGroup") or []:
        for item in group.get("conceptProperties") or []:
            rows.append(map_row(item))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="aspirin")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = fetch_rows(args.query)
    if not rows:
        print("no rows returned")
        return 1
    row = rows[0]
    if args.check:
        current = json.loads(SAMPLE.read_text(encoding="utf-8"))
        for field in CORE_FIELDS:
            if current.get(field) != row.get(field):
                print(f"drift in {field}: sample={current.get(field)!r} live={row.get(field)!r}")
                return 1
        print(
            f"ok: live RxNorm {args.query} first row matches sample "
            f"({row['rxcui']}, {row['term_type']})"
        )
        return 0
    if args.write:
        SAMPLE.write_text(json.dumps(row, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {SAMPLE}")
        return 0
    print(json.dumps(row, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
