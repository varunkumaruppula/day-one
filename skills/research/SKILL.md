---
name: research
description: Filing research across many companies. Use for benchmark questions ("R&D as a share of revenue for software in 2025"), AI value or AI governance comparisons, tariff exposure, headcount and revenue per employee, AI promises against results, deal synergies, or how restructurings worked out across sectors.
argument-hint: <question> [peer set or tickers]
---

# Research across companies

| Question | Tool |
|---|---|
| One metric across companies, with a chart | `benchmark_question(metric, year, ...)` |
| Who talks about AI and AI agents, and what they spend | `scan_filings("ai_index", ...)` |
| AI risk and governance disclosure against peers | `scan_filings("ai_governance", ...)` |
| Tariff exposure as disclosed | `scan_filings("tariffs", ...)` |
| Employees, revenue and cost per employee, workforce cuts | `scan_filings("headcount", ...)` |
| Did AI efficiency claims show up in costs? | `promise_vs_proof(kind="ai", ...)` |
| Did deals bring their synergies? | `promise_vs_proof(kind="synergy", ...)` |
| How did restructurings work out, by sector? | `restructuring_atlas(...)` |
| Anything an expert added to method/scanners.md | `scan_filings("<name>", ...)` |

## Steps

1. Turn the question into the tool's inputs; confirm the companies if unclear.
2. Run it. Lead with the answer, then the two or three numbers that support it.
3. Say what the measure can't show: a count of words measures what a company says, not
   what it does; a verdict shows what happened, not why; a flag such as
   `overlaps_cost_program` means a result can't be credited to one cause.
4. Check any write-up with `verify_brief(study_id, draft, kind=...)` ("scan", "frames",
   "atlas" or "proof").
