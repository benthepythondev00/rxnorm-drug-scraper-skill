#!/usr/bin/env python3
"""Fetch the public Apify Store metadata and write or check data/actor.json."""
from __future__ import annotations

import argparse
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "actor.json"
ACTOR = "benthepythondev/rxnorm-drug-scraper"
ACTOR_URL = f"https://apify.com/{ACTOR}"
API_URL = "https://api.apify.com/v2/acts/benthepythondev~rxnorm-drug-scraper"


def event_prices(ev: dict) -> dict:
    tiers = ev.get("eventTieredPricingUsd") or {}
    prices: dict[str, float] = {}
    for plan in ("FREE", "BRONZE", "SILVER", "GOLD", "PLATINUM", "DIAMOND"):
        if plan in tiers and tiers[plan].get("tieredEventPriceUsd") is not None:
            prices[plan] = tiers[plan]["tieredEventPriceUsd"]
    for plan, tier in sorted(tiers.items()):
        if plan not in prices and isinstance(tier, dict) and tier.get("tieredEventPriceUsd") is not None:
            prices[plan] = tier["tieredEventPriceUsd"]
    if not prices and ev.get("eventPriceUsd") is not None:
        prices["ALL"] = ev["eventPriceUsd"]
    return prices


def latest_pricing(data: dict) -> dict:
    infos = [info for info in (data.get("pricingInfos") or []) if info.get("pricingModel") == "PAY_PER_EVENT"]
    if not infos:
        return {}
    infos.sort(key=lambda info: str(info.get("startedAt") or info.get("createdAt") or ""))
    return infos[-1]


def fetch_actor() -> dict:
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "rxnorm-drug-scraper-skill/1.0", "X-IE-Probe": "1"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)["data"]

    latest = latest_pricing(data)
    charge_events = (latest.get("pricingPerEvent") or {}).get("actorChargeEvents") or {}
    pricing_events = []
    for name in sorted(charge_events):
        ev = charge_events[name]
        pricing_events.append({
            "event": name,
            "title": ev.get("eventTitle"),
            "prices_usd": event_prices(ev),
        })

    return {
        "actor": ACTOR,
        "actor_id": data.get("id"),
        "name": data.get("name"),
        "title": data.get("title"),
        "description": data.get("description"),
        "categories": data.get("categories") or [],
        "store_url": ACTOR_URL,
        "markdown_url": ACTOR_URL + ".md",
        "mcp_url": f"https://mcp.apify.com/?tools={ACTOR}",
        "pricing_events": pricing_events,
        "stats": {
            "total_runs": (data.get("stats") or {}).get("totalRuns"),
            "total_users": (data.get("stats") or {}).get("totalUsers"),
        },
        "generated_from": API_URL,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    snapshot = fetch_actor()
    text = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not OUT.is_file():
            print("missing data/actor.json")
            return 1
        current = json.loads(OUT.read_text(encoding="utf-8"))
        for key in ("actor", "actor_id", "name", "title", "description", "categories", "store_url",
                    "markdown_url", "mcp_url", "pricing_events"):
            if current.get(key) != snapshot[key]:
                print(f"drift in {key}: committed={current.get(key)!r} live={snapshot[key]!r}")
                return 1
        print(f"ok: {snapshot['title']} matches the committed snapshot ({snapshot['actor_id']})")
        return 0
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT}")
        return 0
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
