# Learning guide: own this project before you show it

This guide is for you, the builder. Interviewers will ask about any line of this repo.
Work through it once, and you will be able to explain every part in your own words.

## Day 1 (2 hours): run it and read it

1. `uv sync`, set `EDGAR_IDENTITY`, then `uv run pytest`. All 45 tests should pass.
2. `uv run dayone run CRM --peer-set software --evidence`. Open the HTML report and the
   workbook. Change an addressable share on the Assumptions sheet and watch the Sizing sheet.
3. Read the code in this order, about 15 minutes each:
   `facts.py` (period selection), `engine.py` (reconcile, align, stats, sizing),
   `verify.py` (the three checks), `evidence.py` (MD&A extraction), `service.py`
   (orchestration), `server.py` (the MCP tools).
4. Read `DECISIONS.md`. For each decision, say out loud why the alternative is worse.

## Day 2 (3 hours): change it yourself

- Add a metric: revenue growth over the last year. Write the test first.
- Add a peer set for payments companies to `method/peers.md` and run it.
- Break something on purpose: put one tag in two taxonomy buckets and watch the
  reconciliation flag the double count.

## Day 3 (4 to 6 hours): build the factory proof yourself

Use `/day-one:new-diagnostic working-capital` in Claude Code, then build the module:
days sales outstanding = receivables / revenue x 365; days inventory and days payables
= inventory or payables / cost of revenue x 365; cash conversion cycle = DSO + DIO - DPO.
Record the hours in RESULTS.md. This part is yours from start to finish, and it is the best
story you can tell.

## Ten questions you will be asked, and the honest answers

1. **Who built this?** "I built it with Claude Code, which is how the AI Factory builds. I
   designed the workflow and the checks, reviewed every module, and built the
   working-capital module myself." Make the last part true before you say it.
2. **How do you stop made-up numbers?** Claude never computes. Every number carries a key;
   `verify_pack` checks it. The planted-error test caught 22 of 22 tagged errors.
3. **Why tags?** Without them, only 12 of 22 wrong numbers were caught, because a wrong
   number often equals some other number in the run.
4. **What was hardest?** The data: the `fy` field, quarterly facts inside 10-Ks,
   restatements, company-specific tags, different fiscal year ends.
5. **Does it find real gaps?** The backtest: Salesforce's sales and marketing gap in
   January 2023 was the line that later fell most. Then give the caveats: small sample,
   regression to the mean.
6. **What if a filing contains a prompt injection?** Read-only tools, no outbound channel,
   escaped output, and an eval case that plants one.
7. **Why a plugin and an MCP server?** One plugin works in chat and in Claude Code; the
   server keeps the checks on every surface and works with other MCP clients.
8. **What doesn't it do?** Banks, insurers, IFRS filers, custom tags, client data. Say so.
9. **How would you scale it at BCG?** Experts own `method/`, engineers own the server, the
   eval gate runs in CI, and new modules reuse the shared base.
10. **What would you build next?** Working capital (done, if you did Day 3), a reader for a
    filing's own XBRL to fill custom tags, and a Slack entry point.

## Rules

Public data only. Never use any employer's or client's data or code. Describe the project
as a prototype on public data. Report only results you have measured.
