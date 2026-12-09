# Architecture

## Components

| Layer | What it does | Where |
|---|---|---|
| Surfaces | Claude app chat, desktop app tasks, Claude Code | Anthropic's apps |
| Plugin | Skills (workflow and writing), subagents (reviewer, peer analyst), hooks (write guard, stop-time verification) | `skills/`, `agents/`, `hooks/` |
| MCP server | 33 read-only tools and two report routes | `dayone/server.py` |
| Service | Orchestration shared by the server and the command line | `dayone/service.py` |
| Engine | Pure math: periods, reconciliation, alignment, peer statistics, sizing | `dayone/facts.py`, `dayone/engine.py` |
| Checks | Number, quote and ranking verification; second-source check against the filed 10-K's inline XBRL; leave one peer out | `dayone/verify.py`, `dayone/crosscheck.py`, `dayone/engine.py` |
| Searches | Restructuring 8-Ks (Item 2.05) from the SEC's filing lists; full-text phrase search | `dayone/search.py` |
| Evidence | MD&A extraction and quote selection from 10-K HTML | `dayone/evidence.py` |
| Data | SEC client with identity, rate limit, allowlist and disk cache | `dayone/sec.py` |
| Studies across companies | Turning Point Radar, Promise vs. Proof (cost, AI, deals), restructuring atlas, filing scanners, benchmark analyst on XBRL frames | `dayone/radar.py`, `proof.py`, `atlas.py`, `annual.py`, `scanners.py`, `frames.py` |
| Deal and value tools | Value at stake, fair baseline, first-meeting brief, kickoff pack, AI savings map, Deck Proof | `dayone/stake.py`, `baseline.py`, `meeting.py`, `kickoff.py`, `levers.py`, `deckproof.py` |
| Delivery tools on client files | Value Assurance, intake checker, issue tree and interview checks, public-sector scout | `dayone/value.py`, `intake.py`, `plan.py`, `tenders.py` |
| Factory | Method-to-agent factory, company graph, quality gate, case simulator | `dayone/factory.py`, `graph.py`, `gate.py`, `casesim.py`, `gate/gold.json` |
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
5. `crosscheck_numbers`: opens each 10-K a number came from and finds the same tag and
   period in its inline XBRL. `peer_robustness`: drops each peer in turn.
6. `cost_actions`: 8-Ks with Item 2.05 by the target and peers, from the filing lists,
   with key sentences. `search_filings` on request. Quotes are saved with the run.
7. Claude drafts the pack with keys after every number.
8. `verify_pack`: numbers (including saved robustness numbers), quotes (MD&A, 8-K
   sections, search quotes), rankings. Claude fixes and repeats until it passes.

## The run file

`runs/<run_id>/benchmark.json` holds `companies` (periods, values, ratios, sources with
filing links), `stats` (per period and metric: median, quartiles, target, gap, rank),
`sizing`, `flags`, `alignment` and `meta`. Next to it: `crosscheck.json`,
`robustness.json`, `cost_actions.json` and `evidence/` (MD&A text, 8-K sections and
search quotes that quotes are checked against). Keys such as `stats.p0.sm_pct.median` or
`companies.CRM.periods.0.values.revenue` are dotted paths into this file; that is what a
`[r:key]` tag cites.

## Studies

A tool that works across many companies (or on a client file) saves a study instead of a
run: `studies/<kind>/<study_id>/result.json`, plus `texts/` with the verbatim filing
sentences its quotes come from. Kinds include `radar`, `proof`, `atlas`, `scan`,
`frames`, `baseline`, `meeting`, `kickoff`, `value`, `intake`, `levers` and `case`.
`verify_brief(study_id, draft, kind)` checks a draft against a study the same way
`verify_pack` checks a memo against a run: tags look like
`[r:radar.companies.0.metrics.core_cost_gap_pts]`, and quotes must appear word for word
in the study's texts. Studies are what the company graph links together.

## How a new tool is added

1. The rules go in a Markdown file under `method/`, owned by the experts (weights,
   thresholds, word lists, stages). The code reads them at startup and falls back to the
   documented defaults.
2. One module in `dayone/` with pure functions; network calls go through the SEC client.
3. A service method saves a study, a command in `cli.py`, a read-only tool in `server.py`.
4. Tests on small made-up inputs, a real run saved under `examples/`, and a known answer
   in `gate/gold.json`.
5. For a filing scanner, the factory does steps 1 to 4 with no new code:
   `dayone new-scanner <name> --title ... --topic "name: word, word"`.
