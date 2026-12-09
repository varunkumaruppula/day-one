# Fair baseline

Owned by the pricing team and the cost practice. A pay-for-results fee is paid on savings
against a baseline. These rules set that baseline from public data.

- **Measure:** core cost (sales and marketing + R&D + G&A) as a share of revenue. Using a
  share takes revenue growth out. Restructuring charges are not in core cost.
- **Naive baseline:** the base year's share, frozen.
- **Fair baseline:** the base year's share plus the peers' median change in their share
  since their own base year. If peers' costs fell, part of the client's fall would have
  happened anyway, and the fee should not pay for it. If peers' costs rose, the fair
  baseline rises too.
- **Flags:** a completed deal (8-K Item 2.01) or a big revenue swing means the base needs
  an adjustment that a person agrees with the client.

| Parameter | Value | Note |
|---|---|---|
| align_days | 200 | A peer year counts if it ends this many days from the target's |
| min_peers | 3 | Fewer peers in a year: no adjustment that year |
| max_drift_pts | 5 | The peer adjustment is capped at this many points either way |
| revenue_swing_pct | 25% | A bigger revenue change in one year is flagged |
