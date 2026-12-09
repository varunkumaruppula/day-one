---
name: value-assurance
description: Transformation office tools. Use when someone has an initiative tracker and wants the forecast, slippage flags and a weekly update, or has a client data extract (trial balance) to check before analysis.
argument-hint: <tracker.csv> <actuals.csv> | <trial_balance.csv> <reported_pl.csv>
---

# Value Assurance and data intake

- `value_assurance(tracker_csv, actuals_csv, company, made_up?)`: risk-adjusted forecast
  (target times the chance its stage lands, method/value.md), run rate in the P&L, flags
  (late, under-delivering, stalled, booked early) and a checked weekly update.
- `check_intake(trial_balance_csv, reported_csv)`: maps every account to the cost
  taxonomy (method/intake.md), ties each line to the reported P&L, and lists unmapped
  accounts, duplicates and credits in cost lines, with the accounts behind each gap.

## Steps

1. Ask where the files are; never ask the person to paste client data into chat.
2. Run the tool. For intake, "ready" false means the analysis waits: list the blockers.
3. For the weekly update, lead with what needs a decision this week (the flags).

## Rules

- Client files stay where they are. Don't copy them into the repo or a shared folder.
- If the data is invented, pass made_up=True so every output says so.
- Describe owners by role, not by name.
