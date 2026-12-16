# RxNorm API notes

## Endpoint used by the Actor

```text
GET https://rxnav.nlm.nih.gov/REST/drugs.json?name={query}
```

No RxNav or NLM API key is required. The Actor sends a descriptive User-Agent (`benthepythondev Apify Actor/1.0 (+https://apify.com/benthepythondev)`) and does not use a browser, proxy or login.

The response shape is:

```json
{
  "drugGroup": {
    "name": "aspirin",
    "conceptGroup": [
      {
        "tty": "BPCK",
        "conceptProperties": [
          {
            "rxcui": "2047428",
            "name": "...",
            "synonym": "...",
            "tty": "BPCK",
            "language": "ENG",
            "suppress": "N",
            "umlscui": ""
          }
        ]
      }
    ]
  }
}
```

The Actor flattens every `conceptGroup[].conceptProperties[]` item in group and array order. Each group repeats its `tty` on the individual properties. The `drugGroup.name` field echoes the query and is not included in output rows.

## Field mapping

| Actor field | Upstream key | Transformation |
| --- | --- | --- |
| `rxcui` | `rxcui` | HTML-unescape and whitespace-normalize text |
| `name` | `name` | HTML-unescape and whitespace-normalize text |
| `synonym` | `synonym` | Empty or missing becomes `null` |
| `term_type` | `tty` | Copied as string |
| `language` | `language` | Copied as string |
| `suppress` | `suppress` | Copied as string |
| `umls_cui` | `umlscui` | Empty string becomes `null` |
| `source` | none | Literal `RxNorm` |
| `scraped_at` | none | UTC ISO 8601 timestamp per row |

The Actor does not map `drugGroup.name` or any other upstream key. There are no dropped fields from `conceptProperties` in the observed response.

## What the endpoint returns and what it does not

- `getDrugs` returns clinical drug concepts related to a specified name: in live probes only `BPCK`, `GPCK`, `SBD` and `SCD`.
- It does not return ingredient concepts (`IN`), brand names (`BN`), dose forms (`DF`), NDCs or historical concepts.
- It is not a fuzzy search. Use the separate `getApproximateMatch` endpoint (`/REST/approximateTerm`) or spelling suggestions (`/REST/spellingsuggestions`) if misspelled input matters; the Actor always uses `getDrugs`.
- Query matching is case-insensitive. On 2026-12-16 `ASPIRIN` returned identical rows to `aspirin`.
- Some strength and dose-form strings return zero rows even when they look like a concept name. For example `aspirin 325 MG` returned 30 rows while `aspirin 325 MG Oral Tablet` returned 0, and `aspirin 81 MG` returned 7 while `aspirin 81 MG Oral Tablet` returned 0. Test a query or start from the ingredient or brand name.
- A query with no related concepts returns `{"drugGroup": {"name": "...", "conceptGroup": null}}` or an empty `conceptGroup`. The Actor treats that as a zero-row failure.

## Other RxNorm API resources (not used by this Actor)

| Path | Purpose |
| --- | --- |
| `/REST/rxcui?name=...` | Resolve concept names to RxCUIs |
| `/REST/approximateTerm?term=...` | Approximate and fuzzy matching |
| `/REST/displaynames` | Autocomplete strings |
| `/REST/rxcui/{rxcui}/allProperties` | Full properties for one concept |
| `/REST/rxcui/{rxcui}/ndcs` | NDCs for one concept |
| `/REST/related?tty=...` | Related concepts by term type |

For full details see the [RxNorm API documentation](https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html). The NLM page notes that the RxNav suite will be renamed to RxNorm Tools on 2027-02-10 and its site URL will move to `https://lhncbc.nlm.nih.gov/RxNorm-Tools`; the REST endpoint path is unchanged in that notice.

## Rights, attribution and terms

- The RxNorm normalized names, RxCUIs and terminology created by NLM form a non-proprietary vocabulary in the public domain. The [RxNorm Terms of Service](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html) request acknowledgement when RxNorm data is used.
- The full monthly and weekly RxNorm releases include proprietary source vocabularies and require a free UMLS license to download. The public API returns only the RxNorm vocabulary subset used by `getDrugs`.
- NLM requests this statement for products using RxNorm data: "This product uses publicly available data courtesy of the U.S. National Library of Medicine (NLM), National Institutes of Health, Department of Health and Human Services; NLM is not responsible for the product and does not endorse or recommend this or any other product."
- Cite Nelson SJ, Zeng K, Kilbourne J, Powell T, Moore R. Normalized names for clinical drugs: RxNorm at 6 years. J Am Med Inform Assoc. 2011 Jul-Aug;18(4):441-8. doi: 10.1136/amiajnl-2011-000116.
- Do not imply NLM endorsement. The Actor is an independent wrapper maintained by `benthepythondev`.
- RxNorm releases change over time. Record `scraped_at` and the run or dataset ID with exports, and re-verify clinical or safety decisions against the authoritative source.

## Dated live probes (2026-12-16)

| URL | Status | Result |
| --- | --- | --- |
| `https://rxnav.nlm.nih.gov/REST/drugs.json?name=aspirin` | 200 | 4 concept groups, 164 rows |
| `https://rxnav.nlm.nih.gov/REST/drugs.json?name=metformin` | 200 | 4 concept groups, 134 rows |
| `https://rxnav.nlm.nih.gov/REST/drugs.json?name=advil` | 200 | 2 concept groups, 6 rows |
| `https://rxnav.nlm.nih.gov/REST/drugs.json?name=aspirin%20325%20MG%20Oral%20Tablet` | 200 | 0 rows |
| `https://rxnav.nlm.nih.gov/REST/drugs.json` (no `name`) | 400 | Bad Request |
