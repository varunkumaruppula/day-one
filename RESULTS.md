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

The checks on this run: 131 of 131 numbers found again in 13 filed 10-Ks. Leave one peer
out shows why "no gap" is the right call on SG&A: the gap is -0.2 pts, and dropping one
peer moves it anywhere from -2.6 to +2.8 pts, so it changes side (dropping Dollar General,
Dollar Tree or Walmart flips it) and is flagged fragile, with five peers reporting the line. No
retailer here filed an 8-K with Item 2.05 between 2022-12-07 and 2026-12-07.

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

## 7. Automatic checks and searches (run `962b6476e7e3`, run on 2026-12-07)

### Second source: every number found again in the filed 10-K

`uv run dayone crosscheck 962b6476e7e3`

| Measure | Result |
|---|---|
| Numbers checked | 224, every number the run used |
| Filed 10-K documents opened | 15 |
| Match | 224 |
| Different, not found, no document | 0, 0, 0 |
| Time, first run | 4.5 s; cached after that |

A match means: the same XBRL tag, the same start and end dates, a whole-company context
(no segment), and the same value within the rounding the filing states. Each row of
[examples/crm/crosscheck.csv](examples/crm/crosscheck.csv) gives the number as printed,
its scale and its table row, with a link that opens the 10-K at the SEC's viewer.

`--n 30 --seed 7` checks the same 30 rows as `dayone audit --n 30`: 30 of 30 match. Two
things it settles that took time by hand: Adobe's revenue for the year ending 2023-12-01
is printed as 19,409 (millions) in the "Total revenue" row of Adobe's 10-K for the year
ending 2025-11-28, and HubSpot and Datadog print their statements in thousands.

### Leave one peer out

`uv run dayone robustness 962b6476e7e3`

| Line | Gap (pts) | Dropping one peer (pts) | Same side every time | Biggest move when dropping | Conservative range |
|---|---|---|---|---|---|
| Cost of revenue | +6.1 | 4.2 to 8.8 | Yes, but fragile: five peers report the line | DDOG, NOW | $0.52B to $1.10B |
| Sales and marketing | +6.6 | 4.1 to 6.9 | Yes | ADBE, INTU, WDAY | $0.86B to $1.43B |
| General and administrative | -1.2 | -1.8 to -1.1 | Yes | ADBE, DDOG, INTU | No gap to size |
| Research and development | -8.4 | -11.0 to -8.1 | Yes | ADBE, INTU, NOW | Not sized |
| Other operating items | +1.4 | 1.4 to 1.4 | Yes, but fragile | None moves it | Not sized |

Reading: no single peer makes the sales and marketing gap. Dropping a peer below the
median lifts the median from 27.9% to 30.4%, the worst case for the gap; dropping one
above it lowers the median to 27.7%.

### Cost actions: restructuring 8-Ks (Item 2.05)

`uv run dayone radar 962b6476e7e3 --years 4` (2022-12-07 to 2026-12-07)

| Filed | Company | Workforce, as written | Charges, as written | Accession |
|---|---|---|---|---|
| 2026-10-06 | HubSpot | approximately 7% | $65 million to $75 million | 0001193125-26-414965 |
| 2026-09-29 | Workday | approximately 2.5% | $65 million to $80 million | 0001327811-26-000048 |
| 2026-05-20 | Intuit | approximately 17% | $300 million to $340 million | 0000896878-26-000024 |
| 2026-02-04 | Workday | approximately 2% | $135 million | 0001327811-26-000004 |
| 2026-01-22 | Autodesk | approximately 7% | $135 million to $160 million | 0000769397-26-000006 |
| 2025-02-27 | Autodesk | approximately 9% | $135 million to $150 million | 0000769397-25-000013 |
| 2025-02-05 | Workday | 8.5% | $230 million to $270 million | 0001327811-25-000030 |
| 2024-07-10 | Intuit | approximately 1,800 employees | $250 million to $260 million | 0000896878-24-000030 |
| 2023-01-31 | HubSpot | approximately 7% | $72.0 million to $105.0 million | 0001193125-23-019779 |
| 2023-01-04 | Salesforce | approximately 10 percent | $1.4 billion to $2.1 billion | 0001108524-23-000003 |

No Item 2.05 filing in the window: Adobe, ServiceNow, Datadog. The "as written" columns
are words copied from the quoted sentences, which are in
[examples/crm/cost_actions.json](examples/crm/cost_actions.json) with links.

### Phrase search

`uv run dayone search "AI agents" --run 962b6476e7e3 --forms 10-K --years 1`
(2025-12-07 to 2026-12-07): the SEC's full-text search finds the phrase in 6 of the 8
companies' 10-Ks (Intuit, Workday, Salesforce, HubSpot, ServiceNow, Adobe), each with
quoted sentences; not in Autodesk's or Datadog's. In 2.4 s.

## 8. Tools added in 0.3.0 (run on 2026-12-08)

All on live SEC data unless marked made up. Outputs are under `examples/`; rerun with
`scripts/refresh_examples.sh`.

### Turning Point Radar, software set (`examples/software-radar`)

| Rank | Company | Score | What drives it |
|---|---|---|---|
| 1 | HubSpot | 8 | CEO stepped down (8-K, 2026-11-12); restructuring plan approved 2026-10-01; core cost 19.6 pts above the others' median; 2023 program showed no clear edge |
| 2 | Adobe | 7 | CEO transition (new CEO from 2026-12-01); CFO resigned (June 2026); operating margin up 2.4 pts against 5.1 for the others |
| 2 | Workday | 7 | Co-founder appointed CEO (2026-02-06); two reorganizations in 2026; impairment |
| 4 | Autodesk | 5 | Restructuring (Jan 2026, about 7%); margin fall; repeat restructurer |

A sample partner brief (`examples/software-radar/brief.md`) passed `verify_brief`: 9
numbers and 5 quotes. Before a fix, the classifier counted "Special Advisor to the Chief
Executive Officer" as a CEO change at Salesforce; it now reads the moving person's own
role, and that sentence is a gate case.

### Promise vs. Proof, software set, programs since 2022-12-08

13 programs; 7 judged: kept costs down 2 (Salesforce 2023: -6.7 pts against peers two
years on; Workday FY2023: -5.9), early gain 1 (Workday 2025: -2.9), no clear edge 2
(HubSpot 2023: +2.1; Intuit 2024: +1.1), no clear edge yet 2; 6 too early. Repeat
restructurers: Autodesk, Intuit, Workday.

### AI promise vs. proof and deal synergies, software set

| Company | First 10-K tying AI to efficiency | Verdict | Cost program near it? |
|---|---|---|---|
| ServiceNow | 2023-01-31 | kept costs down (-4.8 pts) | no |
| Salesforce | 2023-03-08 | kept costs down (-6.7) | yes (Jan 2023) |
| Workday | 2023-02-27 | kept costs down (-5.9) | yes (FY2023 charges) |
| HubSpot | 2023-02-16 | no clear edge (+2.1) | yes |
| Intuit | 2024-09-04 | no clear edge (+1.1) | yes |
| Autodesk | 2023-03-14 | no clear edge (+0.2) | no |
| Adobe | 2025-01-13 | no clear edge yet (+1.8) | no |

Deals: five deal years (cash paid for acquisitions of at least 5% of revenue; no 8-K Item
2.01 in the set in four years). None came with a synergy figure in the next 10-K or in an
8-K press release found by full-text search.

### Restructuring atlas, five sectors, six years (`examples/atlas`)

| Sector | Programs | With two years | Kept down | Held | With one year | Early gain |
|---|---|---|---|---|---|---|
| Industrials | 18 | 11 | 18% | 27% | 4 | 0% |
| Semiconductors | 15 | 8 | 12% | 50% | 5 | 40% |
| Software | 13 | 4 | 50% | 50% | 3 | 33% |
| Staples | 16 | 6 | 0% | 83% | 3 | 0% |
| Retail | 0 | | | | | |
| All | 62 | 29 | 17% | 48% | 15 | 20% |

Retailers rarely file Item 2.05 or tag restructuring charges, so none were found.

### Fair baseline, Salesforce's 2023 program (`examples/baseline`)

Base year to 2023-01-31 (core cost 67.4% of revenue). Peers' median change used: -0.5,
-2.4 and -4.5 pts in the three years after. Naive savings $11,792M; fair savings $8,839M;
difference $2,952M.

### Value at stake (`examples/stake`)

| Company | Cost, a year | Working capital, once | Note |
|---|---|---|---|
| Salesforce | $2.14B to $2.94B | $1.36B to $2.73B | DSO 65.4 days (four-quarter average) against a median of 41.4; 126 days at the year end. DPO skipped: cost of revenue is 22% of revenue |
| Target | none above the median | $2.82B to $5.64B | DIO 64.2 days against 37.0; DPO 60.7 against 38.0; Costco's year ends in a different season (flagged) |

### Filing scans (`examples/scans`)

- AI value index, software: HubSpot and ServiceNow first (71.4); Autodesk last (19.6).
  Adobe uses AI words most (37.9 per 10,000 words).
- AI governance, software: no 10-K ties board oversight to AI in one sentence; Intuit,
  ServiceNow and Workday cover 6 of 7 topics.
- Tariffs, retail: Dollar Tree first (13.9 tariff words per 10,000; 6 sentences with
  numbers; 5 sourcing countries), Kroger last.
- Headcount, software: Intuit has the most revenue per employee ($1,153K); Autodesk is
  the only company with fewer employees than a year before (-6.5%).

### Benchmark analyst (`examples/ask`)

R&D as a share of revenue, calendar 2025, software set: median 22.5%, middle half 16.2%
to 28.7%; Salesforce 14.4%. SG&A, retail: Kroger left out because it tags the line another
way.

### Deck Proof (`examples/deckproof`)

Made-up deck with six planted errors: all six found, nothing else flagged. A deck written
from run `962b6476e7e3` passed against the run; a copy with one wrong number ("7.6
points") was caught on slide 2.

### Briefs, packs and made-up-data tools

- First-meeting briefs for HubSpot and Adobe, and kickoff packs for Salesforce (cost,
  growth, M&A) and Target (pricing): every page passed its own check (for example the
  Salesforce cost pack: 39 numbers, 1 quote).
- Value Assurance, made up: the weekly update flags every planted problem (late, stalled,
  under-delivering, booked early); 29 numbers checked.
- Intake checker, made up: all four planted problems found; G&A off by $5.5M, with the
  duplicated and credited accounts named as suspects.
- Issue tree, made up: one blocker and three warnings, as planted. Interview synthesis:
  four quotes, all found in the notes.
- Tender scout, made up: two fits; three skipped (set-aside, too late, outside NAICS).
- Factory: a three-topic climate scanner written in plain words ran on 8 companies'
  10-Ks with no new code; Autodesk covers all three topics, Datadog none.
- Quality gate: 20 of 20 known answers; leadership classifier 10 of 10.

## 9. Still to measure

| Measure | How | Result |
|---|---|---|
| Hand audit: 30 numbers against the 10-K documents | `uv run dayone audit 962b6476e7e3 --n 30` | Automated: 30 of 30 match (`crosscheck --n 30 --seed 7`). By hand: in progress |
| Plugin evals with and without the plugin | `claude plugin eval . --threshold 0.8` | |
| Manual benchmark time (the "before") | Benchmark one company by hand with a timer | |
| Hours to add one tool by hand (see LEARNING_GUIDE.md, Day 3) | Log in this file | |
| Plugin evals for the three 0.3.0 cases | `claude plugin eval .` | |
