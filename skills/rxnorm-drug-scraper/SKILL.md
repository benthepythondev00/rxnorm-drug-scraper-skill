---
name: rxnorm-drug-scraper
description: Look up normalized RxNorm medicine names, RxCUIs, synonyms and term types through the RxNorm Drug Scraper Apify Actor and return structured JSON rows with rxcui, name, synonym, term_type, language, suppress, umls_cui, source and scraped_at. Use for drug name normalization, RxCUI lookup, brand and ingredient searches, medication terminology mapping and clinical drug exports from the NLM RxNorm API.
---

# RxNorm Drug Scraper

## What this skill does

RxNorm Drug Scraper reads the public [NLM RxNorm drugs API](https://rxnav.nlm.nih.gov/REST/drugs.json?name=aspirin) through the [RxNorm Drug Scraper Apify Actor](https://apify.com/benthepythondev/rxnorm-drug-scraper) and returns one structured JSON row per RxNorm clinical drug concept related to a medicine name. One input selects a drug name query and a row limit.

Each row carries `rxcui`, `name`, `synonym`, `term_type`, `language`, `suppress`, `umls_cui`, `source` and `scraped_at`. Use it when a task asks for RxCUI identifiers, normalized medicine names, brand or ingredient lookups, or a clean JSON export of RxNorm clinical drug concepts without writing an HTTP client for the RxNav API.

The Actor calls only `GET https://rxnav.nlm.nih.gov/REST/drugs.json?name={query}` and flattens `drugGroup.conceptGroup.*.conceptProperties.*` in upstream order. The query is matched by RxNorm as a concept name, not with fuzzy search. On 2026-12-16 the default `aspirin` query had 164 rows ordered BPCK, GPCK, SBD, SCD, so the default 3 rows are packs rather than tablets. Read the verified limits below before treating a run as a complete drug list.

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `rxcui` | string | RxNorm concept identifier | `"2047428"` |
| `name` | string | Normalized RxNorm concept name | `"aspirin 150 MG Rectal Suppository"` |
| `synonym` | string or null | Source synonym from RxNorm | `"ASA 150 MG Rectal Suppository"` |
| `term_type` | string | RxNorm term type (`tty` upstream) | `"SCD"` |
| `language` | string | Language code from RxNorm | `"ENG"` |
| `suppress` | string | RxNorm suppress flag | `"N"` |
| `umls_cui` | string or null | UMLS CUI when RxNorm returns one; null in observed runs | `null` |
| `source` | string | Always `RxNorm` | `"RxNorm"` |
| `scraped_at` | string | UTC timestamp when the row was written, with `+00:00` | `"2026-12-16T19:38:53.017398+00:00"` |

Full field mapping and observed counts are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/rxnorm-drug-scraper-skill --skill rxnorm-drug-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/rxnorm-drug-scraper`

No RxNav or NLM API key is needed. Only your Apify token is required to run the Actor.

## Cost rule

The Actor charges `$0.002` per row saved to the dataset on the Apify Free plan (`$2.00` per 1,000 results) plus a `$0.00005` Actor Start event at the default 512 MB memory. Paid plans pay less per row: `$0.0018` on Bronze, `$0.0017` on Silver and `$0.0016` on Gold, with start events of `$0.000045`, `$0.0000425` and `$0.00004`. The Store page shows the lowest plan price, from `$1.60` per 1,000 results.

Only rows actually pushed are billed, not `maxResults` alone. The worst-case Free plan cost for one call is `maxResults * $0.002 + $0.00005`: `$0.00605` for 3 rows, `$0.02005` for 10, `$0.20005` for 100 and `$2.00005` for 1,000. A failed run that pushes zero rows still bills the start event (`$0.00005` on Free). State the worst-case estimate before the first paid run and cap the call with `maxTotalChargeUsd`. The bundled script computes the cap automatically and accepts `--max-charge-usd`.

## Verified limits and traps

These behaviors were checked live against the Actor, its runs and the RxNorm API on 2026-12-16:

1. `maxResults` slices the upstream concept list from the start. The default `{"query":"aspirin","maxResults":3}` returned 1 BPCK and 2 GPCK pack rows, not ingredient aspirin or a single aspirin tablet. The full `aspirin` response had 164 rows in this order: 1 BPCK, 6 GPCK, 46 SBD and 111 SCD. Raise `maxResults` to fetch more and filter locally with `--term-type SCD` or `--term-type SBD` for clinical drugs.
2. The query is a normalized RxNorm concept-name lookup, not a fuzzy or substring search. It is case-insensitive (`ASPIRIN` returned the same 3 rows as `aspirin`). Single ingredient and brand names returned rows: `aspirin` 164, `acetaminophen` 583, `metformin` 134, `advil` 6, `lipitor` 4, `tylenol` 8, `lisinopril` 21, `atorvastatin` 32, `amoxicillin` 93, `hydrochlorothiazide` 153, `omeprazole` 42, `albuterol` 39, `caffeine` 124 and `insulin` 37. Strength and dose-form phrases often returned zero rows: `aspirin 325`, `aspirin 325 MG Oral Tablet`, `aspirin 81 MG Oral Tablet`, `metformin 500 MG`, `81 mg aspirin`, `advil 200 MG`, `lipitor 20 MG` and `albuterol sulfate` all returned 0. Some shorter multi-word names work (`aspirin 81 MG` 7, `aspirin 325 MG` 30, `aspirin oral tablet` 14, `metformin hydrochloride` 134). Start with the ingredient or brand name and filter locally.
3. Zero matching rows fail the run. The Actor raises `RxNorm returned no matching records. Check the input filters and try again.` and the synchronous API answers HTTP 400 `run-failed`. Only the start event is billed. An explicit empty string query `{"query":"","maxResults":3}` fails earlier because RxNorm answers HTTP 400 without a name, and the Actor raises `RxNorm did not return a usable response after retries.`
4. The Apify platform validates input before a run starts. Empty input `{}` uses the schema defaults (`aspirin`, `maxResults: 3`) and returned 3 rows. `maxResults` must be 1 to 1,000; `0` and `1001` answer HTTP 400 `invalid-input` and no run starts. The `query` schema default applies only when the key is absent, so an explicit empty string passes schema validation and fails inside the Actor.
5. `maxResults` is an upper bound, not a page size. `aspirin` with `maxResults: 1000` returned all 164 available rows and charged 164 result events. There is no pagination or offset input, so queries with more than 1,000 upstream rows cannot be fully retrieved by one call.
6. `umls_cui` is `null` on every sampled row. The `umlscui` field was empty in all 164 `aspirin` rows and all 1,052 rows from ten other live queries (1,216 rows total), so the Actor maps it to `null`. Use `rxcui` as the concept identifier; do not read a null `umls_cui` as an unmapped row.
7. `synonym` can be `null`. Two of the 164 `aspirin` rows had no synonym: the GPCK concepts `904664` and `904668`. On the same 164 rows, `language` was `ENG` and `suppress` was `N` everywhere.
8. Row types are limited to clinical drugs. Across live probes only `BPCK`, `GPCK`, `SBD` and `SCD` appeared. The Actor does not return ingredient concepts (`IN`), brand names (`BN`), dose forms (`DF`), NDCs or historical concepts, and it does not use the RxNorm approximate-match endpoint.
9. Transient upstream statuses 408, 425, 429, 500, 502, 503 and 504 are retried up to 4 attempts with 2, 4, 6 and 8 second backoff. Non-transient statuses such as 400 stop immediately and fail the run.
10. Every row gets a separate `scraped_at` timestamp in UTC with a `+00:00` suffix, and `source` is always `RxNorm`. Record the run or dataset ID with saved exports when freshness matters.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py \
  --query aspirin --max-results 3
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py \
  --query aspirin --max-results 3 --dry-run
```

Fetch a full base-name result and keep only unbranded clinical drugs without extra Actor cost:

```bash
python3 skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py \
  --query aspirin --max-results 164 --term-type scd --sort name

python3 skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py \
  --query metformin --max-results 134 --term-type scd,sbd --require-synonym
```

Useful flags: `--query` (default `aspirin`), `--max-results` (1 to 1,000, default 3), `--term-type` (comma-separated, case-insensitive), `--rxcui` (comma-separated), `--name-contains`, `--require-synonym`, `--sort` (`none`, `name`, `rxcui`, `term-type`), `--max-charge-usd`, `--timeout 300`, `--output rows.json`, `--token ...`. Run `--help` for the full list. Local filters inspect only the rows returned by the paid call and do not fetch more rows.

## Actor inputs

The Actor reads two optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `query` | string | `"aspirin"` | Drug name, ingredient or brand name passed to RxNorm `name`; must be non-empty when supplied |
| `maxResults` | integer | `3` | 1 to 1,000; truncates the upstream concept list from the start |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~rxnorm-drug-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00605&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"aspirin","maxResults":3}'
```

The `maxTotalChargeUsd` cap goes in the URL query string, never in the JSON body. See [references/rxnorm-api.md](references/rxnorm-api.md) for the upstream endpoint, response shape, rights and attribution.

## Workflow

1. Pick a base ingredient or brand name that RxNorm recognizes (`aspirin`, `metformin`, `advil`, `lipitor`). Avoid strength and dose-form phrases unless you verified the phrase returns rows.
2. Decide how many rows you need. For clinical tablets and capsules, fetch a larger slice (up to 1,000) and filter locally by `term_type` (`SCD` or `SBD`). State the worst-case Free plan cost before the first paid run.
3. Run with `--dry-run`, then run with the cap set.
4. Keep `rxcui` for joins; keep `name`, `term_type` and `synonym` for human review. Do not expect `umls_cui` to be populated.
5. For monitoring, save an Apify Task with the same input and compare rows by `rxcui` across runs. Expect row order to follow RxNorm `conceptGroup` order.
6. If a run fails with `RxNorm returned no matching records.`, simplify the query to a base name first. If the upstream returns more than 1,000 rows, split the work by more specific names because the Actor has no pagination.
7. When medical, legal or safety decisions depend on a record, verify it against the authoritative RxNorm source and a qualified professional. The Actor returns terminology data, not medical advice.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, defaults, validation, retries, failures, permissions and tiered cost caps.
- [references/output-fields.md](references/output-fields.md): all 9 output fields with upstream paths, a live sample row, observed counts and null behavior.
- [references/rxnorm-api.md](references/rxnorm-api.md): the RxNorm drugs endpoint, response shape, mapped and dropped fields, public-domain and UMLS terms and reuse notes.
- [examples/input-default.json](examples/input-default.json): runnable Actor input.
- [examples/real-sample-output.json](examples/real-sample-output.json): the first row returned by the live Actor run on 2026-12-16.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [RxNorm Drug Scraper on Apify](https://apify.com/benthepythondev/rxnorm-drug-scraper). Related Apify Actors: [RxNav Drugs Scraper](https://apify.com/benthepythondev/rxnav-drugs-scraper), [OpenFDA Drug Intelligence](https://apify.com/benthepythondev/openfda-drug-intelligence), [DailyMed Drug Labels Scraper](https://apify.com/benthepythondev/dailymed-drug-labels-scraper), [PubChem Compounds Scraper](https://apify.com/benthepythondev/pubchem-compounds-scraper), [ChEMBL Molecules Scraper](https://apify.com/benthepythondev/chembl-molecules-scraper).

RxNorm normalized names and RxCUIs are public domain data from the U.S. National Library of Medicine. This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product. Cite: Nelson SJ, Zeng K, Kilbourne J, Powell T, Moore R. Normalized names for clinical drugs: RxNorm at 6 years. J Am Med Inform Assoc. 2011 Jul-Aug;18(4):441-8. doi: 10.1136/amiajnl-2011-000116.
