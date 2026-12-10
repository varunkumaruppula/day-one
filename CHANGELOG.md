# Changelog

## 0.4.0

The showcase page grows from a demo into a sketch of a real team tool. Everything runs in
the visitor's browser; anything that would need a real team behind it is marked Demo.

- **Where every number comes from:** click any number on the page (each company's share,
  the typical company, the gap, the savings, the profit, the hero numbers) to see the
  filing, the exact line and its label in the filed data, the math, and a link to the
  report on SEC.gov. The middle opens the list of similar companies, lowest to highest
- **Confidence on every finding:** High, Medium or Low with the reason in plain words,
  from checks the engine already makes: the number of similar companies (the method asks
  for 5), whether the company's lines add up to its profit, and whether the answer holds
  when each similar company is left out in turn
- **Re-check this page:** the browser redoes 595 shares, middles, gaps and savings from
  the raw filed amounts and reports how many match
- **Views:** partner (just the answer), consultant, analyst (raw amounts, filed labels,
  formal line names) and new joiner (everything explained)
- **What-if sliders** for how much of each gap can be closed, next to Day-One's own
  estimate, which stays fixed
- **Next steps** for the biggest gap, from the method files: ideas to test, data to ask
  for and questions for an industry expert, with copy-as-to-do and add-to-notes
- **Compare two companies** of the same type, line by line
- **Take it with you:** a CSV whose shares, medians, quartiles and savings are live
  formulas (checked in LibreOffice: its totals equal the engine's), a one-page memo with
  sources, an email draft and a slide picture, all marked "Draft for consultant review.
  Not investment advice."; links to the workbook, slide and memo the tools made
- **A simpler first read:** a clean header, an "In simple words" box and a map of the page at
  the top, a one-line answer to "why does this matter?", numbered steps in "Try it" with the
  explanations shown on the page (how to read the bars, what each confidence level means),
  and the page opens in the explained ("new joiner") view
- **The 25 tools, explained on the page:** each card shows what the tool does, an everyday
  comparison and what it found on real companies (or on sample data, labeled), under a
  five-step picture of how the tools fit into an adviser's work
- **Team tools** (in "Built for real case teams"): search (in the tools section), what's new (filings since
  the last refresh, numbers changed since your last visit, the 2023 check against now),
  Ask Day-One (answers only from the page's checked numbers, with sources, and says "I
  don't know" otherwise; simple matching, no live AI), notes (per page or pinned to a
  number, downloadable), following (a company's newest filings), share (a link that
  restores the company, view, comparison, what-if and open card) and my activity
- **Built for real case teams:** a case room and a team usage page on a made-up company
  (Demo), your own real usage counts, a page for the risk team, a "try to trick it" demo
  using the planted instruction from `evals/injection-in-filing`, and a 90-day pilot plan
  with its measures and no results claimed
- `scripts/make_showcase.py` adds the filing, label and amount behind each number for all
  15 companies, the confidence reasons, next steps, filings and the trick text
- Tests: every shown share is recomputed from its filed amounts; confidence, next steps
  and news come from real inputs; the team features are on the page and demos say so

## 0.3.1

A one-click showcase for people who don't code.

- `showcase/index.html`: one self-contained web page that explains Day-One in plain words,
  with a guided tour, a tap-to-explain meaning for every technical word, and working demos
  on the real results: the cost check for 15 companies with a savings toggle, the Turning
  Point Radar, Promise vs. Proof, the fair baseline, Deck Proof on the sample deck, a
  "fool the checker" game, the 2023 backtest, and all 25 tools in plain words
- Every one of the 25 tools opens in its own demo window, with Previous and Next to browse
  all 25: real results where they exist (briefs, value at stake, benchmarks, scans, the
  company graph, the quality gate, a gradable practice case) and clearly labeled sample
  data where a client's data would go (Value Assurance, data intake, issue tree, expert
  interviews, the public-sector scout). Tables turn into cards on phones
- The page tells one simple story first, written for a reader with no business or tech
  background: what Day-One is, why it matters (a lemonade-stand example), one real company,
  a "Can you trust it?" check you can try, and the 25 tools as 25 plain questions in five
  jobs. The bigger demos sit under "More details"
- `scripts/make_showcase.py` rebuilds the page's numbers from the saved outputs and fresh
  benchmark runs, so the page never carries a hand-typed result;
  `scripts/refresh_examples.sh` runs it last
- `.github/workflows/pages.yml` publishes the page with GitHub Pages
- Tests: the page's data block parses and keeps its draft and not-advice labels; every one
  of the 25 tools has a demo and its data; sample-data demos say so

## 0.3.0

From one diagnostic to a toolkit: every idea in the project proposal's idea bank is now a
command and a Claude tool, on live SEC data or clearly labeled made-up data.

- **Win work:** Turning Point Radar (`turning_points`, `dayone watch`), first-meeting
  brief (`meeting_brief`), value at stake with quarter-average working capital
  (`value_at_stake`), public-sector scout (`public_sector_scout`, SAM.gov with a key)
- **Prove value:** Promise vs. Proof for cost programs, AI-efficiency claims and deals
  (`promise_vs_proof` with kind `cost`, `ai`, `synergy`), fair baseline for
  pay-for-results deals (`fair_baseline`), Value Assurance (`value_assurance`)
- **Deliver faster:** kickoff pack for cost, growth, pricing and M&A cases
  (`kickoff_pack`), Deck Proof (`check_deck`), benchmark analyst on XBRL frames with
  charts (`benchmark_question`), headcount view, data intake checker (`check_intake`),
  issue tree to work plan (`check_issue_tree`), interview guide and synthesis check
- **Lead with insight:** AI value index, AI governance benchmark, tariff exposure X-ray
  (`scan_filings`), restructuring atlas over five sectors (`restructuring_atlas`), AI
  savings map from expert assumptions only (`ai_savings_map`, ships empty)
- **Build the factory:** method-to-agent factory (`dayone new-scanner`, `check_method`),
  company knowledge graph (`company_graph`), quality gate with known answers
  (`quality_gate`, `gate/gold.json`), case simulator (`practice_case`)
- Studies (radar, proof, scans, baselines, briefs, kickoff packs) are saved with IDs, and
  `verify_brief(study_id, draft, kind)` checks any draft written from one
- The leadership classifier reads the moving person's own role, so "adviser to the CEO"
  is not a CEO change; sentences wrapped in the HTML source stay whole
- Retailers that report no R&D get a core cost (SG&A alone)
- The SEC client starts on first use, so local-file tools need no `EDGAR_IDENTITY`
- 33 MCP tools, 15 skills, 152 tests, 12 eval cases, 20 known answers in the gate

## 0.2.0

- `crosscheck_numbers` tool and `dayone crosscheck`: finds every number of a run in the
  filed 10-K's own inline XBRL tags and writes the number as printed, its scale, its
  table row and a viewer link. Real run: 224 of 224 match
- `peer_robustness` tool and `dayone robustness`: leave one peer out, per line
- `cost_actions` tool and `dayone radar`: restructuring 8-Ks (Item 2.05) by the target
  and peers, with verbatim sentences on workforce and charges
- `search_filings` tool and `dayone search`: SEC full-text phrase search with quotes
- Quotes from the radar and the search, and the robustness numbers, are saved with the
  run, so `verify_pack` and the stop hook accept them
- The HTML report gains an "Automatic checks and searches" section
- `audit` and `crosscheck` share one fact order, so a seed picks the same rows
- 61 tests

## 0.1.0

- MCP server with seven read-only tools and HTML and Excel report routes
- Engine: annual periods by end date, reconciliation, peer alignment, Excel-compatible
  quartiles, explicit sizing assumptions
- Verifier for numbers, quotes and ranking claims; stop hook and reviewer subagent
- Skills: diagnose, pack, peers, proposal, new-diagnostic
- Real examples (Salesforce now and as of 2023-01-03; Target), backtest, planted-error test
- 45 tests, 9 plugin eval cases, CI workflow, Cloud Run deployment
