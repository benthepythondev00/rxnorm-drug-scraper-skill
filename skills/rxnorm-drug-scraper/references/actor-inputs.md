# Actor inputs and run behavior

Actor: `benthepythondev/rxnorm-drug-scraper` (Actor ID `q4MqsHNneBacsjR5r`, public, not deprecated).

## Input schema

| Key | Type | Required | Default | Bounds | Purpose |
| --- | --- | --- | --- | --- | --- |
| `query` | string | no | `"aspirin"` | non-empty when supplied | Drug name, ingredient or brand name sent to RxNorm as the `name` query parameter |
| `maxResults` | integer | no | `3` | 1 to 1,000 | Maximum rows saved to the default dataset; slices the upstream list from the start |

The schema declares `required: []`. Empty input `{}` runs the schema defaults (`aspirin`, `maxResults: 3`). The Actor code reads `inp.get("query")` and `inp.get("maxResults")`, clamps `maxResults` to 1..1,000 and passes `query` through as an HTTP query parameter. Because the schema default is applied only when the key is missing, an explicit `{"query": ""}` sends no `name` parameter to RxNorm and fails.

## Platform validation observed live on 2026-12-16

| Input | Result |
| --- | --- |
| `{}` | HTTP 201, 3 rows, schema defaults applied |
| `{"query":"","maxResults":3}` | HTTP 400 `run-failed`, run log shows RxNorm HTTP 400 and `RxNorm did not return a usable response after retries.` |
| `{"query":"aspirin","maxResults":0}` | HTTP 400 `invalid-input`, message `Field input.maxResults must be >= 1`, no run started |
| `{"query":"aspirin","maxResults":1001}` | HTTP 400 `invalid-input`, message `Field input.maxResults must be <= 1000`, no run started |
| `{"query":"zzzznotadrugxyz","maxResults":3}` | HTTP 400 `run-failed`, run log shows `RxNorm returned no matching records. Check the input filters and try again.` |
| `{"query":"ASPIRIN","maxResults":3}` | HTTP 201, same 3 rows as lowercase `aspirin` |

## Request construction

The Actor builds `GET https://rxnav.nlm.nih.gov/REST/drugs.json` with query parameters rendered from the input (`name={query}`), URL-encoding the query. It sends:

```text
user-agent: benthepythondev Apify Actor/1.0 (+https://apify.com/benthepythondev)
accept: application/json, application/xml, text/xml, text/plain;q=0.9, */*;q=0.8
accept-language: en-US,en;q=0.9
```

The request timeout is 90 seconds. Retries cover 4 attempts with 2, 4, 6 and 8 second backoff for statuses 408, 425, 429, 500, 502, 503 and 504 and for transport errors. Any other non-200 status, including 400, stops retrying immediately. A run fails when no usable response arrives or when the flattened row list is empty.

## Row assembly and truncation

1. Parse the JSON response and follow `drugGroup.conceptGroup.*.conceptProperties.*` in array order.
2. Map `rxcui`, `name`, `synonym`, `tty` to `term_type`, `language`, `suppress` and `umlscui` to `umls_cui`.
3. Add `source: "RxNorm"` and a per-row UTC `scraped_at`.
4. Drop rows whose mapped fields are all empty.
5. Slice `rows[:maxResults]`.
6. Raise `RxNorm returned no matching records. Check the input filters and try again.` if the slice is empty.
7. Push each row separately to the default dataset.

The query has no filtering, sorting or pagination input. `maxResults` only truncates the upstream order.

## Permissions and runtime defaults

- Permissions: limited, `runPermissions: ["datasets.write"]` only.
- Default run options: build `latest`, timeout 300 seconds, memory 512 MB.
- Dataset view fields: `rxcui`, `name`, `synonym`, `term_type`, `language`, `suppress`, `umls_cui`, `source`, `scraped_at`.

## Tiered pay-per-event pricing

Pricing metadata observed on the public Actor API on 2026-12-16 (pricing change started 2026-07-18):

| Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| `apify-actor-start` (once per run at 512 MB) | `$0.00005` | `$0.000045` | `$0.0000425` | `$0.00004` |
| `apify-default-dataset-item` (per row saved) | `$0.002` | `$0.0018` | `$0.0017` | `$0.0016` |

Per 1,000 results that is `$2.00` on Free, `$1.80` on Bronze, `$1.70` on Silver and `$1.60` on Gold; the Store page displays the lowest plan price (`from $1.60 / 1,000 results`).

Worst-case Free plan caps for one call (`maxResults * $0.002 + $0.00005`):

| `maxResults` | Worst-case cap |
| --- | --- |
| 3 | `$0.00605` |
| 10 | `$0.02005` |
| 100 | `$0.20005` |
| 1,000 | `$2.00005` |

Only rows pushed are billed. A successful `aspirin` run with `maxResults: 1000` pushed 164 rows and recorded 1 start event plus 164 result events. A failed unknown-query run recorded 1 start event and 0 result events.

Pass `maxTotalChargeUsd` in the synchronous endpoint URL query string, never in the JSON body:

```text
POST https://api.apify.com/v2/acts/benthepythondev~rxnorm-drug-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.00605&memory=512
```
