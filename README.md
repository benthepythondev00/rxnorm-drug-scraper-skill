# RxNorm Drug Scraper: Agent Skill (SKILL.md) for coding agents

RxNorm Drug Scraper is an Apify Actor that reads the public NLM RxNorm drugs API and returns one structured JSON row per normalized RxNorm clinical drug concept related to a medicine name. This repository packages it as a portable agent skill (`skills/rxnorm-drug-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can look up RxCUIs, normalized medicine names, synonyms and term types without writing an HTTP client for the RxNav API.

The skill teaches an agent when to use the Actor, which input keys it reads, what each paid run costs and how to cap it, and which behaviors were verified against live runs and the RxNorm API on 2026-12-16. The bundled Python script uses only the standard library, validates inputs, prints the exact request and charge cap with `--dry-run`, calls the Apify REST API, filters and sorts returned rows locally and can write them to a file.

## Install

```bash
npx skills add benthepythondev00/rxnorm-drug-scraper-skill --skill rxnorm-drug-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token and no RxNorm or NLM key exists to set.

## Quick start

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

The Actor is billed at `$0.002` per row saved plus a `$0.00005` Actor Start event on the Apify Free plan at 512 MB (`$2.00` per 1,000 results; paid plans go lower, to `$0.0016` per row on Gold). The worst-case cap for a call is `maxResults * $0.002 + $0.00005`: `$0.00605` for 3 rows, `$0.02005` for 10, `$0.20005` for 100 and `$2.00005` for 1,000. State the estimate before the first paid run and keep the `maxTotalChargeUsd` cap. A failed run with zero rows pushes no result rows, and the start event still applies.

## What is inside

| File | Contents |
| --- | --- |
| [skills/rxnorm-drug-scraper/SKILL.md](skills/rxnorm-drug-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py](skills/rxnorm-drug-scraper/scripts/query_rxnorm_drugs.py) | Standard-library CLI: validates query and row limit, estimates cost, enforces a charge cap, calls the Apify REST API and applies local filters and sorting. |
| [skills/rxnorm-drug-scraper/references/actor-inputs.md](skills/rxnorm-drug-scraper/references/actor-inputs.md) | Actor input keys, platform validation, retry rules, truncation behavior, failures, permissions and tiered cost caps. |
| [skills/rxnorm-drug-scraper/references/output-fields.md](skills/rxnorm-drug-scraper/references/output-fields.md) | Every output field with its upstream path, a live sample row, observed counts and null behavior. |
| [skills/rxnorm-drug-scraper/references/rxnorm-api.md](skills/rxnorm-drug-scraper/references/rxnorm-api.md) | The RxNorm drugs endpoint, response shape, mapped fields, rights and attribution and dated live probes. |
| [skills/rxnorm-drug-scraper/examples/input-default.json](skills/rxnorm-drug-scraper/examples/input-default.json) | Runnable Actor input (`{"query":"aspirin","maxResults":3}`). |
| [skills/rxnorm-drug-scraper/examples/input-brand.json](skills/rxnorm-drug-scraper/examples/input-brand.json) | Brand-name Actor input (`{"query":"advil","maxResults":6}`). |
| [skills/rxnorm-drug-scraper/examples/real-sample-output.json](skills/rxnorm-drug-scraper/examples/real-sample-output.json) | The first row returned by a live Actor run on 2026-12-16. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Actor API, including tiered prices, and fails on drift with `--check`. |
| [scripts/make_sample.py](scripts/make_sample.py) | Rebuilds or checks the sample row from the public RxNorm drugs endpoint with the Actor field mapping. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented limits, script validation, cost caps, local filters, dry-run CLI, snapshot consistency, sample rows and prohibited links. |

## Data source and limits

The Actor calls the public RxNorm drugs endpoint: `https://rxnav.nlm.nih.gov/REST/drugs.json?name={query}`. No RxNav or NLM API key is required. The Actor runs with limited permissions and requests only `datasets.write`.

Behaviors worth knowing before you rely on a result:

- **Default rows are packs, not tablets.** The default input `{"query":"aspirin","maxResults":3}` returned 1 BPCK and 2 GPCK pack rows on 2026-12-16. The full `aspirin` response had 164 rows in upstream order: 1 BPCK, 6 GPCK, 46 SBD and 111 SCD. Raise `maxResults` and filter locally by `term_type`.
- **Query is a concept-name lookup, not fuzzy search.** `ASPIRIN` returned the same rows as `aspirin`, but strength and dose-form phrases often return zero rows: `aspirin 325 MG Oral Tablet`, `aspirin 81 MG Oral Tablet`, `metformin 500 MG`, `81 mg aspirin`, `advil 200 MG` and `albuterol sulfate` all returned 0 on 2026-12-16. `aspirin 81 MG` (7 rows), `aspirin 325 MG` (30 rows), `aspirin oral tablet` (14 rows) and `metformin hydrochloride` (134 rows) did return rows.
- **Zero matching rows fail the run.** Unknown queries and zero-row strength phrases fail with `RxNorm returned no matching records. Check the input filters and try again.` (sync HTTP 400 `run-failed`) and still bill the start event. An explicit empty string query fails because RxNorm answers HTTP 400 without a name, and the Actor raises `RxNorm did not return a usable response after retries.`
- **Platform validation runs before the Actor.** Empty input `{}` uses schema defaults (`aspirin`, `maxResults: 3`). `maxResults` must be 1 to 1,000; `0` and `1001` return HTTP 400 `invalid-input` and no run starts. The `query` default applies only when the key is missing.
- **The row cap is 1,000.** `aspirin` with `maxResults: 1000` returned all 164 available rows and charged 164 result events. There is no pagination, so queries with more than 1,000 rows cannot be fully retrieved by one call.
- **`umls_cui` is `null` in observed runs.** All 164 `aspirin` rows and all 1,052 rows from ten other live queries (1,216 total) had `umls_cui: null` because upstream `umlscui` was empty. Use `rxcui` as the concept identifier.
- **`synonym` can be `null`.** Two of 164 `aspirin` rows had no synonym (GPCK concepts `904664` and `904668`). `language` was `ENG` and `suppress` was `N` on every sampled row.
- **Term types are clinical drugs only.** Observed values are `BPCK`, `GPCK`, `SBD` and `SCD`. The Actor does not return ingredients, brand names, dose forms, NDCs or historical concepts, and it does not use the approximate-match endpoint.

## Rights and attribution

RxNorm normalized names and RxCUIs are created by the U.S. National Library of Medicine and are in the public domain. NLM requests acknowledgement, and the full RxNorm releases require a free UMLS license to download. This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product. Cite: Nelson SJ, Zeng K, Kilbourne J, Powell T, Moore R. Normalized names for clinical drugs: RxNorm at 6 years. J Am Med Inform Assoc. 2011 Jul-Aug;18(4):441-8. doi: 10.1136/amiajnl-2011-000116. See the [RxNorm Terms of Service](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html) and [RxNorm API documentation](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html).

The skill package is an independent wrapper maintained by `benthepythondev`, not an NLM product. Preserve attribution and review the NLM terms before redistributing bulk rows. Terminology data is not medical advice; verify consequential decisions against the authoritative source.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
python3 scripts/make_sample.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Actor API and confirms the committed metadata still matches the live Actor. `make_sample.py --check` calls the public RxNorm drugs endpoint and confirms the sample row still matches the first `aspirin` concept.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/rxnorm-drug-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/rxnorm-drug-scraper
- Markdown twin: https://apify.com/benthepythondev/rxnorm-drug-scraper.md

Related Apify Actors: [RxNav Drugs Scraper](https://apify.com/benthepythondev/rxnav-drugs-scraper), [OpenFDA Drug Intelligence](https://apify.com/benthepythondev/openfda-drug-intelligence), [DailyMed Drug Labels Scraper](https://apify.com/benthepythondev/dailymed-drug-labels-scraper), [PubChem Compounds Scraper](https://apify.com/benthepythondev/pubchem-compounds-scraper), [ChEMBL Molecules Scraper](https://apify.com/benthepythondev/chembl-molecules-scraper).

## License

MIT for the skill package and scripts. RxNorm data comes from the U.S. National Library of Medicine and is subject to its terms and requested acknowledgement above.
