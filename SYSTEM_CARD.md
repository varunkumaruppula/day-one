# System card: Day-One Cost Diagnostic 0.1.0

## Intended use

A first-cut cost benchmark of a US public company against peers, for consultants preparing
for day one of a cost case or a proposal. Every output is a draft for consultant review.

## Not intended for

Investment decisions, valuation, credit decisions, or any use with confidential client
data. Not for banks, insurers, real estate companies or IFRS filers (declined by design).

## Data

Public SEC filings: XBRL company facts from data.sec.gov and 10-K documents from sec.gov.
Company-specific XBRL tags are not in the SEC's standard data, so some lines can be missing;
the tool flags them rather than estimating.

## Method

Taxonomy mapping (expert-owned Markdown), annual period selection by end date,
reconciliation to operating income, peer alignment by closest fiscal year end, median and
quartiles (Excel's `QUARTILE.INC` definition), and savings sized as gap x revenue x an
explicit addressable share. See METHOD.md.

## Evaluation

| Evaluation | Result |
|---|---|
| Unit and integration tests | 45 passing, offline |
| Verifier, planted errors | 22/22 tagged numbers, 3/3 quotes, 1/1 ranking claims caught; 0 false alarms |
| Verifier without tags | 12/22: tags are required |
| Workbook against engine | All check cells OK after recalculation |
| Point-in-time backtest (8 software companies) | Rank correlation -0.90 between the sales and marketing gap in January 2023 and its change by the latest year |
| Plugin evals (9 cases) | Defined with mocks from real runs; run with `claude plugin eval` |

## Known limitations and failure modes

- Small or unusual peer sets make medians fragile; fewer than 5 peers raises a flag.
- Cost of revenue can include non-cash amortization of acquired intangibles; the memo must
  say so before sizing that gap.
- The backtest sample is small, and companies above the median tend to move back toward
  it anyway (regression to the mean). Treat it as directional evidence.
- The model can still misword a hypothesis or skip a step; the verifier, the stop hook, the
  reviewer subagent and the evals each catch part of that, and a person signs off.

## Human oversight

Peers are confirmed by the user before benchmarking. Every number is verified before
display. The pack ends with a sign-off line in `CASE.md`. Nothing is sent anywhere.

## Versioning

Plugin, method and engine versions are stamped on every output and folded into the run ID.
