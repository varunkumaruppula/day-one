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
