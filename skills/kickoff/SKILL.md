---
name: kickoff
description: First-meeting brief and Day-Zero kickoff pack for a company, from SEC filings. Use before a partner's first meeting, or in the first week of a new cost, growth, pricing or M&A case.
argument-hint: <ticker> [cost|growth|pricing|mna]
---

# First meeting and first week

- `meeting_brief(ticker, peer_set or peers)`: one page for a partner's first meeting:
  costs against peers, the last year's turning points, the track record on cost
  programs, value at stake, and three questions to open with.
- `kickoff_pack(ticker, case_type, ...)`: the first-week fact base, shaped by the type of
  case, with the five-year table, first-week questions and the data request.

Both pages come back already checked (`checked.passed`).

## Steps

1. Confirm the peers (use the `peers` skill if they aren't given).
2. Run the tool. If `checked.passed` is false, say what failed; don't show the page as
   final.
3. Show the page. If you edit it, keep every `[r:...]` tag next to its number and check
   again with `verify_brief(study_id, draft, kind="meeting")` or `kind="kickoff"`.
4. Point out the two or three facts that most change the conversation.

## Rules

- Describe events by role ("the CEO stepped down"), never profile people.
- Value at stake: the cost prize is yearly, working capital is cash once. Never add them.
- Public data only. The pack is a starting point to replace with client data.
