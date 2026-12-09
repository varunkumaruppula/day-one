# System card: Day-One Consulting Toolkit 0.3.1

## Intended use

First drafts for consultants working on US public companies: a cost benchmark against
peers, companies at a turning point, checks of announced cost programs, deck proofreading,
value at stake, fair baselines, kickoff packs, filing scans and research across sectors.
Tools for client data (Value Assurance, intake, interviews, tenders) are built and shown on
made-up data. Every output is a draft for consultant review.

## Not intended for

Investment decisions, valuation, credit decisions, or profiling people. Client files are
read where they are and never copied into the repo or sent anywhere. Not for banks, insurers, real estate companies or IFRS filers (declined by design).

## Data

Public SEC filings: XBRL company facts and filing lists from data.sec.gov, 10-K and 8-K
documents from sec.gov, XBRL frames, and the SEC's full-text search at efts.sec.gov.
Optional: SAM.gov's public opportunities API, only with a key in `SAM_API_KEY`.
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
| Unit and integration tests | 157 passing, offline |
| Quality gate (`dayone gate`) | 20 of 20 known answers, including 10 of 10 leadership sentences |
| Deck Proof on a planted deck | 6 of 6 planted errors found, no false alarms |
| Second source (Salesforce run) | 224 of 224 numbers found again in the filed 10-Ks' inline XBRL |
| Verifier, planted errors | 22/22 tagged numbers, 3/3 quotes, 1/1 ranking claims caught; 0 false alarms |
| Verifier without tags | 12/22: tags are required |
| Workbook against engine | All check cells OK after recalculation |
| Point-in-time backtest (8 software companies) | Rank correlation -0.90 between the sales and marketing gap in January 2023 and its change by the latest year |
| Plugin evals (12 cases) | Defined with mocks from real runs; run with `claude plugin eval` |

## Known limitations and failure modes

- Small or unusual peer sets make medians fragile; fewer than 5 peers raises a flag, and
  the leave-one-peer-out check shows how far each gap moves.
- The cost-action radar sees only 8-Ks with Item 2.05. Cuts announced only in a press
  release or a 10-Q are missed, so "none found" is not proof of none.
- The cross-check confirms the tool read the filing correctly; it cannot catch an error
  in the company's own filing.
- Cost of revenue can include non-cash amortization of acquired intangibles; the memo must
  say so before sizing that gap.
- The backtest sample is small, and companies above the median tend to move back toward
  it anyway (regression to the mean). Treat it as directional evidence.
- Scanners count words in filings: they measure what a company says, not what it does.
  The employee count comes from the 10-K's own sentence; an unusual phrasing can be
  missed (the tool then leaves the company out rather than guess).
- Promise vs. Proof shows what core cost did against peers after a promise, not why. A
  cost program next to an AI claim or a deal is flagged, because the change can't be
  credited to one cause.
- The radar's score ranks where to look first; it is not a forecast. Leadership events
  are described by role, and 13D filer names are not read.
- The AI savings map depends entirely on expert assumptions; it computes nothing without
  them.
- The model can still misword a hypothesis or skip a step; the verifier, the stop hook, the
  reviewer subagent and the evals each catch part of that, and a person signs off.

## Human oversight

Peers are confirmed by the user before benchmarking. Every number is verified before
display. The pack ends with a sign-off line in `CASE.md`. Nothing is sent anywhere.

## Versioning

Plugin, method and engine versions are stamped on every output. Method and engine
versions, with the inputs and source filings, are folded into the run ID.
