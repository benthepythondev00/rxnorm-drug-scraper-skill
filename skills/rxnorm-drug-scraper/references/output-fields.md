# Output fields and live sample

Every row is one item in the default Apify dataset. The Actor emits 9 fields in every live run:

| Field | Type | Upstream path | Notes |
| --- | --- | --- | --- |
| `rxcui` | string | `rxcui` | RxNorm concept identifier; unique in the 164-row aspirin run |
| `name` | string | `name` | Normalized RxNorm concept name, including pack and dose-form text |
| `synonym` | string or null | `synonym` | Null when RxNorm has no synonym for the concept |
| `term_type` | string | `tty` | Observed values: `BPCK`, `GPCK`, `SBD`, `SCD` |
| `language` | string | `language` | Observed `ENG` in every sampled row |
| `suppress` | string | `suppress` | Observed `N` in every sampled row |
| `umls_cui` | string or null | `umlscui` | Null in all 1,216 sampled rows because the upstream value was empty |
| `source` | string | added | Always `RxNorm` |
| `scraped_at` | string | added | UTC ISO 8601 timestamp with `+00:00`, written per row |

## Live sample row

First row of the live default run on 2026-12-16 (run `FRJtnrHCE2Fh0yJtg`, input `{"query":"aspirin","maxResults":3}`, charged 1 start event plus 3 result events):

```json
{
  "rxcui": "2047428",
  "name": "{100 (acetaminophen 250 MG / aspirin 250 MG / caffeine 65 MG Oral Tablet [Excedrin]) / 24 (acetaminophen 250 MG / aspirin 250 MG / diphenhydramine citrate 38 MG Oral Tablet [Excedrin PM Triple Action]) } Pack [Excedrin PM Triple Action Caplets and Excedrin Extra Strength Pain Reliever]",
  "synonym": "Excedrin PM Triple Action Caplets and Excedrin Extra Strength Pain Reliever Kit",
  "term_type": "BPCK",
  "language": "ENG",
  "suppress": "N",
  "umls_cui": null,
  "source": "RxNorm",
  "scraped_at": "2026-12-16T19:38:53.017398+00:00"
}
```

## Observed counts on 2026-12-16

| Query | Rows | Term types |
| --- | --- | --- |
| `aspirin` | 164 | 1 BPCK, 6 GPCK, 46 SBD, 111 SCD |
| `acetaminophen` | 583 | BPCK, GPCK, SBD, SCD |
| `metformin` | 134 | SBD, SCD |
| `metformin hydrochloride` | 134 | SBD, SCD |
| `advil` | 6 | SBD |
| `lipitor` | 4 | SBD |
| `tylenol` | 8 | SBD |
| `lisinopril` | 21 | SBD, SCD |
| `atorvastatin` | 32 | SBD, SCD |
| `amoxicillin` | 93 | BPCK, GPCK, SBD, SCD |
| `hydrochlorothiazide` | 153 | SBD, SCD |
| `omeprazole` | 42 | BPCK, GPCK, SBD, SCD |
| `albuterol` | 39 | SBD, SCD |
| `caffeine` | 124 | BPCK, GPCK, SBD, SCD |
| `insulin` | 37 | BPCK, GPCK, SBD, SCD |
| `aspirin 81 MG` | 7 | GPCK, SCD |
| `aspirin 325 MG` | 30 | not recorded |
| `aspirin oral tablet` | 14 | GPCK, SCD |

Queries that returned 0 rows and therefore produced a FAILED run: `aspirin 325`, `aspirin 325 MG Oral Tablet`, `aspirin 81 MG Oral Tablet`, `metformin 500 MG`, `81 mg aspirin`, `advil 200 MG`, `lipitor 20 MG`, `albuterol sulfate`, `ASPRIN` (misspelling) and `zzzznotadrugxyz`.

## Nulls and quirks

- `umls_cui`: all 164 `aspirin` rows and all 1,052 rows from ten other live queries (`acetaminophen`, `metformin`, `advil`, `lipitor`, `tylenol`, `caffeine`, `insulin`, `amoxicillin`, `lisinopril`, `omeprazole`) had `umls_cui: null`. Upstream `conceptProperties[].umlscui` was the empty string on each row. Do not rely on this field.
- `synonym`: 2 of 164 `aspirin` rows were null, GPCK concepts `904664` (aspirin 325 MG / pravastatin 80 MG pack) and `904668` (aspirin 81 MG / pravastatin 40 MG pack).
- `name` length in the `aspirin` run ranged from 25 to 286 characters; pack names can contain `{...}` and `[...]` text.
- `scraped_at`: each row carries its own microsecond timestamp in UTC (`+00:00`), written in a tight loop at push time.
- `source`: always the literal string `RxNorm`.
- `rxcui`: string, not integer, so leading zeros and joins in JSON/CSV stay exact.
- `term_type` is the renamed upstream `tty`; do not look for a `tty` key in Actor output.
