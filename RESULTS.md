# Results

Every number here comes from public SEC filings or from running this repo. Rerun any of it
with the commands shown. Blank cells are measurements still to be made; they stay blank
until they are measured.

## 1. Salesforce against seven software peers (run `962b6476e7e3`)

Latest fiscal year ending 2026-01-31; peers matched to their closest fiscal year.

| Line | Salesforce | Peer median | Best quartile | Gap (pts) | Rank |
|---|---|---|---|---|---|
| Cost of revenue | 22.3% | 16.2% | 10.7% | +6.1 | 2 of 6 |
| Sales and marketing | 34.5% | 27.9% | 27.3% | +6.6 | 2 of 8 |
| General and administrative | 7.2% | 8.5% | 7.9% | -1.2 | 7 of 8 |
| Research and development | 14.4% | 22.8% | 20.2% | -8.4 | 8 of 8 |
| Operating margin | 20.1% | 13.7% | 24.7% | +6.3 | 4 of 8 |

Savings range: $2.14B (to the median) to $2.94B (to the best quartile) a year. Flags:
Workday and Intuit don't tag cost of revenue in standard XBRL; 1.4% of Salesforce's revenue
and 3.7% of Autodesk's sit in operating lines outside the taxonomy.

```bash
uv run dayone run CRM --peer-set software --evidence
```

## 2. Target against six retail peers (run `fcf4a9b42083`)

Everyone is compared on combined SG&A, because no retailer here splits sales and marketing
from G&A. Target's cost of revenue (72.1% against a 75.9% median) and SG&A (20.6% against
20.7%) are at or below the peer median, so the tool reports **no first-cut gap to size**. A
diagnostic that can say "no gap" is more trustworthy than one that always finds savings.
Kroger is flagged twice: it reports cost of sales excluding depreciation, and it tags SG&A
with its own element.

## 3. Backtest: Salesforce as of 2023-01-03 (run `1338a307ccf4`)

On 2023-01-04, Salesforce filed an 8-K under Item 2.05 (Costs Associated with Exit or
Disposal Activities): "The Plan includes a reduction of the Company's current workforce by
approximately 10 percent and select real estate exits and office space reductions within
certain markets." Running Day-One with only the filings filed by the day before:

| Line | Salesforce (FY ending 2022-01-31) | Peer median | Gap (pts) | Rank |
|---|---|---|---|---|
| Sales and marketing | 44.7% | 29.1% | +15.6 | 2 of 8 |
| Cost of revenue | 26.5% | 19.9% | +6.6 | 1 of 6 |
| Operating margin | 2.1% | 4.4% | -2.3 | 5 of 8 |

The first-cut range then was $2.60B to $3.38B a year. By the fiscal year ending 2026-01-31,
Salesforce's sales and marketing had fallen to 34.5% of revenue (-10.2 points) and its
operating margin had risen to 20.1%.

### Across all eight software companies

Each company is benchmarked against the other seven as of 2023-01-03, then compared with
its latest fiscal year (`scripts/backtest.py`).

**Sales and marketing.** Rank correlation between the gap then and the change since:
**-0.90** (n = 8). Companies above the median then fell 6.5 points on average; companies at
or below it fell 1.1 points.

| Company | Year then | Then | Peer median | Gap | Latest year | Latest | Change |
|---|---|---|---|---|---|---|---|
| HUBS | 2021-12-31 | 50.0% | 29.1% | +20.8 | 2025-12-31 | 44.1% | -5.9 |
| CRM | 2022-01-31 | 44.7% | 29.1% | +15.6 | 2026-01-31 | 34.5% | -10.2 |
| NOW | 2021-12-31 | 38.9% | 29.1% | +9.8 | 2025-12-31 | 33.0% | -5.8 |
| ADSK | 2022-01-31 | 37.0% | 29.1% | +7.9 | 2026-01-31 | 32.9% | -4.1 |
| DDOG | 2021-12-31 | 29.1% | 37.0% | -7.9 | 2025-12-31 | 27.9% | -1.2 |
| WDAY | 2022-01-31 | 28.4% | 37.0% | -8.6 | 2026-01-31 | 27.4% | -1.1 |
| INTU | 2022-07-31 | 27.7% | 37.0% | -9.3 | 2026-07-31 | 25.8% | -1.9 |
| ADBE | 2021-12-03 | 27.4% | 37.0% | -9.6 | 2025-11-28 | 27.3% | -0.1 |

**General and administrative:** rank correlation -0.71 (n = 8).
**Total operating expenses:** rank correlation +0.31 (n = 6), no clear relationship.

How to read this honestly:

- Eight companies is a small sample, and companies far above a median tend to move back
  toward it anyway (regression to the mean). This is directional evidence that the gaps
  the tool flags are the ones that later move, not proof.
- Salesforce was *below* the peer median on total operating expenses in early 2023 (71.4%
  against 76.4%). Only the line-by-line view found its gap. That is the argument for
  benchmarking lines, not totals.

```bash
uv run python scripts/backtest.py --peer-set software --as-of 2023-01-03 --metric sm_pct
```

## 4. Verifier: planted errors

Starting from the example memo (which passes), one error is planted at a time
(`scripts/planted_errors.py`).

| Planted error | Planted | Caught |
|---|---|---|
| Tagged number nudged (1 pt, 10% or 2 pts) | 22 | 22 |
| Same nudge with all tags removed | 22 | 12 |
| One word changed inside a quote | 3 | 3 |
| "Second-highest" changed to "highest" | 1 | 1 |
| False alarms on the clean memo | - | 0 |

The untagged result is why the skills require a source tag after every number.

## 5. Workbook against engine

The Salesforce workbook was recalculated in LibreOffice. Every check cell compares a live
Excel formula with the engine's value. Medians, both quartiles, and both savings cases
match on every row.

## 6. Speed and footprint

| Measure | Result |
|---|---|
| Cold cache, 8 companies: benchmark | 2.6 s, 14 SEC requests |
| Cold cache, including fetching and parsing the 10-K for evidence | 5.3 s end to end |
| Warm cache | 0.9 s benchmark, 1.6 s end to end |
| Cache size for 8 companies | 40 MB |

## 7. Still to measure

| Measure | How | Result |
|---|---|---|
| Hand audit: 30 numbers against the 10-K documents | `uv run dayone audit 962b6476e7e3 --n 30` | |
| Plugin evals with and without the plugin | `claude plugin eval . --threshold 0.8` | |
| Manual benchmark time (the "before") | Benchmark one company by hand with a timer | |
| Hours to add a second module (working capital) | Log in this file | |
