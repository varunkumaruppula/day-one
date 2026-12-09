# Method

The method's parameters live in `method/`, owned by domain experts. This page explains
what the engine does with them.

## Data

- **Numbers:** the SEC's companyfacts API (XBRL facts as filed), US GAAP tags only.
- **Words:** the latest 10-K's MD&A section (Item 7), as verbatim sentences.

## Periods

A fact counts as annual if it comes from a 10-K (or amendment) and covers 350 to 380 days.
Periods are keyed by end date; the latest filing wins; `as_of` drops facts filed later.

## Mapping and reconciliation

Each bucket in `method/taxonomy.md` lists tags in order of preference, applied period by
period. Then:

- implied operating expenses = revenue - cost of revenue - operating income
- residual = implied operating expenses - (R&D + sales and marketing + G&A, or SG&A)
- |residual| within 1% of revenue: reconciles; above: "other operating items"; below:
  double counting, so the company leaves the peer statistics

## Peer statistics

Peers are matched to the target's fiscal year by closest end date (within 200 days). For
each metric: median, 25th and 75th percentiles (Excel `QUARTILE.INC` definition), count,
and the target's rank (1 = highest). For costs the best quartile is the 25th percentile; for
margins it is the 75th. If any company lacks separate sales and marketing and G&A lines,
everyone is compared on combined SG&A.

## Sizing

For each line marked "sized" in `method/sizing.md` and above the peer median:

- conservative = (target ratio - peer median) x revenue x addressable share
- stretch = (target ratio - best quartile) x revenue x addressable share

A stretch saving above a third of its line triggers a sense check. R&D is not sized on
day one.

## Flags

stale or misaligned peers, double counting, other operating items, missing standard tags,
combined SG&A, fewer than five peers, cost of revenue excluding depreciation, skipped peers.

## Checks after the benchmark

- **Second source.** Each number comes from the SEC's companyfacts API. The cross-check
  opens the 10-K document named by the number's accession number, reads its inline XBRL,
  and looks for the same tag with the same start and end dates in a context without
  segments. Printed digits times 10^scale, negative when `sign="-"`, a dash counts as
  zero. Equal within the filing's own rounding (`decimals`) is a match.
- **Leave one peer out.** For each line, drop each peer in turn, recompute the median of
  the rest, the gap, and the conservative sizing at the same addressable share. A gap
  that stays on the same side of the median every time doesn't hang on one company. A
  line with fewer than `min_peers` peers left after dropping one is flagged fragile.
- **Cost actions.** An 8-K whose item list includes 2.05 (costs associated with exit or
  disposal activities), filed in the window by the target or a peer. The window ends on
  the run's as-of date, so a backtest never sees later filings.

## Method files for the 0.3.0 tools

Each tool reads its rules from a Markdown file that experts own; the code falls back to
the documented defaults if a value is missing, and `dayone check-method` lists anything a
tool couldn't use.

| File | Tool | What the experts set |
|---|---|---|
| `radar.md` | Turning Point Radar | Signal weights and the conversation each opens; window, cost-gap and margin thresholds |
| `proof.md` | Promise vs. Proof | Clear-edge threshold, alignment window, charge threshold, repeat window |
| `stake.md` | Value at stake | Balance sheet tags, shares of each working capital gap, minimum peers |
| `baseline.md` | Fair baseline | Peer alignment, minimum peers, cap on the peer adjustment, revenue swing flag |
| `meeting.md` | First-meeting brief | Questions by topic, in priority order |
| `kickoff.md` | Kickoff pack | First-week questions and data requests by case type |
| `scanners.md` | Filing scanners, AI and deal promises, factory scanners | Words per topic, sections, weights, deal threshold |
| `value.md` | Value Assurance | Stage chances, stalled days, under-delivery threshold |
| `intake.md` | Intake checker | Account-name words per taxonomy key, tie tolerance |
| `levers.md` | AI savings map | Addressable share and AI impact by function, with sources (ships empty) |
| `tenders.md` | Public-sector scout | NAICS codes, offer words, excluded set-asides, minimum days to respond |
