# Value Assurance

Owned by the transformation office. Rules for tracking a program's initiatives from idea
to the P&L, forecasting what will land, and flagging slippage. They work on the client's
initiative tracker; the example in `examples/value` uses made-up data for a fictional
company.

Stages, and the chance that an initiative at that stage lands its full target:

| Stage | Name | Chance it lands | Note |
|---|---|---|---|
| L0 | Idea | 10% | Named, not yet sized with data |
| L1 | Validated | 25% | Sized with client data, owner agreed |
| L2 | Planned | 50% | Plan, milestones and budget approved |
| L3 | Executing | 75% | Actions under way |
| L4 | Delivered | 90% | Actions done; savings not yet seen in the P&L |
| L5 | In the P&L | 100% | Savings visible in the ledger |

| Parameter | Value | Note |
|---|---|---|
| stalled_days | 60 | An initiative that hasn't changed stage for this long is stalled |
| under_delivery | 15% | At L5, a run rate this far below target is under-delivering |
| run_rate_months | 3 | The run rate is the average of the last months of savings, times 12 |

Flags, in order of urgency:

- **Late:** the planned date to reach L5 has passed and the initiative is not at L5.
- **Under-delivering:** at L5, but the run rate is below target by more than the threshold.
- **Stalled:** no stage change for longer than `stalled_days`.
- **Booked early:** savings are recorded while the initiative is below L4. Check the books.
