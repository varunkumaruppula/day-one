# Turning Point Radar

Owned by industry and practice experts. The radar scores each company by adding the weight
of every kind of signal it shows (each kind counts once). A score ranks where to look first;
the consultant decides what it means. Change a weight or a conversation here and the next
run uses it, with no code change.

| Signal | Weight | Conversation |
|---|---|---|
| ceo_change | 3 | A new leader's first-100-days agenda |
| cfo_change | 2 | Finance priorities under a new CFO |
| other_top_change | 1 | Support through a leadership transition |
| restructuring | 2 | Making this round of cuts last |
| repeat_restructuring | 1 | Breaking the cycle of repeated cost programs |
| weak_track_record | 1 | Why past savings did not hold against peers |
| impairment | 1 | A portfolio review after a write-down |
| deal_completed | 1 | Integration and synergy capture |
| restatement | 3 | Finance controls and reporting |
| activist_stake | 3 | A value-creation plan before an activist sets one |
| cost_gap | 2 | Cost position against peers |
| margin_fall | 2 | Margin recovery against peers |

| Parameter | Value | Meaning |
|---|---|---|
| window_days | 365 | How far back to look for filings |
| cost_gap_pts | 3 | Core cost (sales and marketing + R&D + G&A, % of revenue) at least this many points above the others' median |
| margin_fall_pts | 2 | Two-year operating-margin change at least this many points worse than the others' median change |

Where the signals come from:

- **Leadership:** 8-K Item 5.02. Only top roles count (CEO, CFO, COO, President), and only
  when a sentence says someone was appointed, resigned, retired, stepped down or left.
  Pay plans, severance policies, board seats and repeats of old news are routine.
- **Restructuring, impairment, deal completed, restatement:** 8-K Items 2.05, 2.06, 2.01, 4.02.
- **Activist stake:** a Schedule 13D about the company. The radar does not read who filed it.
- **Cost gap, margin fall:** the company's own 10-K numbers against the others in the set.
- **Weak track record, repeat restructuring:** from Promise vs. Proof. A weak track record means a past program was judged "no clear edge" or "faded", which needs two full fiscal years after it; "no clear edge yet" does not count.
