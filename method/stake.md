# Value at stake

Owned by the working capital and cost practices. Three views of what closing the gap to
peers could be worth, from public filings. They are never added together:

- **Cost:** the sizing in `sizing.md`, a yearly saving.
- **Working capital:** days of receivables (DSO), inventory (DIO) and payables (DPO)
  against the peers' median. Closing part of a gap releases cash once.
- **Margin:** the operating margin gap to the peer median, a yearly amount. It overlaps
  with the cost view, so it is shown as context.

How working capital is sized:

- DSO = receivables / revenue x 365. DIO = inventory / cost of revenue x 365.
  DPO = payables / cost of revenue x 365. All at the fiscal year end.
- Gap = the target's days minus the peers' median (for DPO, the median minus the target,
  because paying later is the lever).
- Cash released = gap x one day of revenue (DSO) or cost of revenue (DIO, DPO) x share.
- At least 3 peers must report a measure, or it is not sized.

| Key | XBRL tags | Note |
|---|---|---|
| receivables | AccountsReceivableNetCurrent, ReceivablesNetCurrent | Net of allowances |
| inventory | InventoryNet, InventoryFinishedGoods | Software companies usually have none |
| payables | AccountsPayableCurrent, AccountsPayableTradeCurrent | Trade payables only; accrued liabilities make days look longer |

| Key | Conservative share | Stretch share | Note |
|---|---|---|---|
| dso | 50% | 100% | Collections and billing terms |
| dio | 50% | 100% | Inventory planning; depends on service levels |
| dpo | 25% | 50% | Supplier terms are sensitive; small suppliers get paid on time |

| Parameter | Value | Note |
|---|---|---|
| min_peers | 3 | Fewer peers reporting a measure: not sized |
| dpo_min_cogs_share | 40% | Below this share of revenue, payables mostly pay for operating costs, so DPO on cost of revenue isn't meaningful (most software companies) |
| year_end_gap_days | 45 | Peers whose fiscal year ends further from the target's on the calendar are flagged, because balances are seasonal |

Days use the average of the four quarter-end balances in the fiscal year when the 10-Qs
report them, so a year-end peak (annual billing in the last quarter, holiday inventory)
does not decide the answer. The year-end days are shown next to them.
