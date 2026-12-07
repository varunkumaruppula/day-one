# Architecture

## Components

| Layer | What it does | Where |
|---|---|---|
| Surfaces | Claude app chat, desktop app tasks, Claude Code | Anthropic's apps |
| Plugin | Skills (workflow and writing), subagents (reviewer, peer analyst), hooks (write guard, stop-time verification) | `skills/`, `agents/`, `hooks/` |
| MCP server | Seven read-only tools and two report routes | `dayone/server.py` |
| Service | Orchestration shared by the server and the command line | `dayone/service.py` |
| Engine | Pure math: periods, reconciliation, alignment, peer statistics, sizing | `dayone/facts.py`, `dayone/engine.py` |
| Checks | Number, quote and ranking verification | `dayone/verify.py` |
| Evidence | MD&A extraction and quote selection from 10-K HTML | `dayone/evidence.py` |
| Data | SEC client with identity, rate limit, allowlist and disk cache | `dayone/sec.py` |
| Method | Expert-owned Markdown, parsed at startup | `method/`, `dayone/method.py` |
| Outputs | Excel with live formulas, HTML report, run JSON | `dayone/report.py`, `dayone/store.py` |

## What loads where

| Part of the plugin | Claude app chat | Desktop app tasks | Claude Code |
|---|---|---|---|
| Skills | Loads | Loads | Loads |
| Subagents | Ignored | Loads | Loads |
| Hooks | Ignored | Loads | Loads |
| Remote MCP server (fixed URL) | Listed on the plugin's Connectors tab; works once connected | Loads | Loads |
| Local MCP server | Ignored | Loads when the task runs on your computer | Loads |

That table is why verification is a server tool (D-008).

## One run, step by step

1. `resolve_company`: ticker or name to CIK, industry, fiscal year end, scope.
2. `propose_peers`: a curated set or a same-industry set, confirmed by the user.
3. `run_benchmark`: companyfacts for each company; annual periods by end date; taxonomy
   mapping; reconciliation; peer alignment; statistics; sizing; run ID; Excel and HTML.
4. `get_evidence`: the latest 10-K (filed by the as-of date), MD&A section, verbatim
   sentences per line above the median; full MD&A stored for quote checks.
5. Claude drafts the pack with keys after every number.
6. `verify_pack`: numbers, quotes, rankings. Claude fixes and repeats until it passes.

## The run file

`runs/<run_id>/benchmark.json` holds `companies` (periods, values, ratios, sources with
filing links), `stats` (per period and metric: median, quartiles, target, gap, rank),
`sizing`, `flags`, `alignment` and `meta`. Keys such as `stats.p0.sm_pct.median` or
`companies.CRM.periods.0.values.revenue` are dotted paths into this file; that is what a
`[r:key]` tag cites.
