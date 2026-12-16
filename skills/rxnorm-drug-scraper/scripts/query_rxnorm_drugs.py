#!/usr/bin/env python3
"""Run the RxNorm Drug Scraper Apify Actor from the CLI.

Standard library only. Prints dataset rows as JSON. Use --dry-run to see the
exact request and charge cap without making a paid call. Local filters
(--term-type, --rxcui, --name-contains, --require-synonym, --sort) only inspect
the rows returned by the Actor; they do not fetch more rows.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~rxnorm-drug-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.002
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000
MEMORY_MB = 512
SORT_MODES = ("none", "name", "rxcui", "term-type")
TERM_TYPE_RE = re.compile(r"^[A-Z0-9]{2,8}$")
RXCUI_RE = re.compile(r"^[0-9]+$")


def build_payload(args: argparse.Namespace) -> dict:
    query = (args.query or "").strip()
    if not query:
        raise ValueError("--query must be a non-empty drug name, ingredient or brand name")
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")
    return {"query": query, "maxResults": args.max_results}


def parse_csv(raw: str | None) -> list[str]:
    values: list[str] = []
    for part in str(raw or "").split(","):
        value = part.strip()
        if not value:
            continue
        if value not in values:
            values.append(value)
    return values


def parse_term_types(raw: str | None) -> list[str]:
    term_types: list[str] = []
    for value in parse_csv(raw):
        upper = value.upper()
        if upper not in term_types:
            term_types.append(upper)
    for value in term_types:
        if not TERM_TYPE_RE.fullmatch(value):
            raise ValueError(
                "--term-type accepts comma-separated term type codes such as SCD, SBD, GPCK or BPCK"
            )
    return term_types


def parse_rxcuis(raw: str | None) -> list[str]:
    rxcuis = parse_csv(raw)
    for value in rxcuis:
        if not RXCUI_RE.fullmatch(value):
            raise ValueError("--rxcui accepts comma-separated numeric RxCUI identifiers")
    return rxcuis


def estimate_cost(payload: dict) -> float:
    return round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return estimate_cost(payload)


def local_filters(
    rows: list,
    term_types: list[str] | None = None,
    rxcuis: list[str] | None = None,
    name_contains: str = "",
    require_synonym: bool = False,
    sort: str = "none",
) -> list:
    if sort not in SORT_MODES:
        raise ValueError(f"--sort must be one of {', '.join(SORT_MODES)}")
    wanted_term_types = set(term_types or [])
    wanted_rxcuis = set(rxcuis or [])
    needle = (name_contains or "").strip().lower()
    kept = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if wanted_term_types:
            if str(row.get("term_type") or "").upper() not in wanted_term_types:
                continue
        if wanted_rxcuis:
            if str(row.get("rxcui") or "") not in wanted_rxcuis:
                continue
        if needle:
            if needle not in str(row.get("name") or "").lower():
                continue
        if require_synonym and not row.get("synonym"):
            continue
        kept.append(row)

    if sort == "none":
        return kept
    if sort == "name":
        return sorted(kept, key=lambda r: str(r.get("name") or "").lower())
    if sort == "term-type":
        return sorted(
            kept,
            key=lambda r: (
                str(r.get("term_type") or ""),
                str(r.get("name") or "").lower(),
            ),
        )
    return sorted(kept, key=lambda r: _rxcui_sort_key(str(r.get("rxcui") or "")))


def _rxcui_sort_key(value: str) -> tuple:
    if RXCUI_RE.fullmatch(value):
        return (0, int(value), "")
    return (1, 0, value)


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
            "User-Agent": "rxnorm-drug-scraper-skill/1.0",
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


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the RxNorm Drug Scraper Apify Actor and print JSON rows.",
        epilog=(
            "Cost: $0.002 per row saved plus a $0.00005 Actor Start event on the Apify Free "
            "plan at 512 MB. The worst-case cap is maxResults * $0.002 + $0.00005. The query "
            "is a normalized RxNorm concept-name lookup, not a fuzzy search, and strength or "
            "dose-form phrases often return zero rows. maxResults slices the upstream concept "
            "list from the start, so the default 3 aspirin rows are pack concepts rather than "
            "tablets. The row cap is 1000. umls_cui is null in observed runs. A run with zero "
            "matching rows fails and still bills the start event."
        ),
    )
    p.add_argument("--query", default="aspirin",
                   help="Drug name, ingredient or brand name sent to RxNorm (default aspirin).")
    p.add_argument("--max-results", type=int, default=3,
                   help="Maximum rows to fetch, 1 to 1000 (default 3, the store default).")
    p.add_argument("--term-type", default="",
                   help="Local filter: comma-separated term types such as SCD, SBD, GPCK or BPCK.")
    p.add_argument("--rxcui", default="",
                   help="Local filter: comma-separated numeric RxCUI identifiers to keep.")
    p.add_argument("--name-contains", default="",
                   help="Local filter: keep rows whose name contains this text, case-insensitive.")
    p.add_argument("--require-synonym", action="store_true",
                   help="Local filter: drop rows whose synonym is null or empty.")
    p.add_argument("--sort", choices=SORT_MODES, default="none",
                   help="Local sort of returned rows: none, name, rxcui or term-type.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is maxResults * $0.002 + $0.00005.")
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
        term_types = parse_term_types(args.term_type)
        rxcuis = parse_rxcuis(args.rxcui)
        estimate = estimate_cost(payload)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        result = {
            "dry_run": True,
            "method": "POST",
            "url": request_url(cap, args.timeout),
            "headers": {"Authorization": "Bearer <APIFY_TOKEN>", "Content-Type": "application/json"},
            "body": payload,
            "max_total_charge_usd": cap,
            "estimated_cost_usd": estimate,
            "memory_mb": MEMORY_MB,
            "local_filters": {
                "term_types": term_types,
                "rxcuis": rxcuis,
                "name_contains": (args.name_contains or "").strip(),
                "require_synonym": args.require_synonym,
                "sort": args.sort,
            },
            "note": (
                "Local filters run after the paid Actor call and do not add cost. "
                "The query is a normalized RxNorm concept-name lookup, not a fuzzy search; "
                "strength and dose-form phrases often return zero rows and fail the run. "
                "maxResults slices the upstream concept list from the start, so the default 3 "
                "aspirin rows are pack concepts rather than tablets. The cap is worst-case; "
                "billing counts rows pushed. The 1000 row cap truncates larger queries. "
                "umls_cui is null in observed runs. A run with zero rows fails without pushing "
                "a row and still bills the start event."
            ),
        }
        print(json.dumps(result, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rows = local_filters(
        rows,
        term_types=term_types,
        rxcuis=rxcuis,
        name_contains=args.name_contains,
        require_synonym=args.require_synonym,
        sort=args.sort,
    )
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        pathlib.Path(args.output).write_text(text, encoding="utf-8")
        print(json.dumps({"rows": len(rows), "output": args.output, "max_total_charge_usd": cap}))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
