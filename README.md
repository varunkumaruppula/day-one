# Day-One Consulting Toolkit

[![CI](https://github.com/varunkumaruppula/day-one/actions/workflows/ci.yml/badge.svg)](https://github.com/varunkumaruppula/day-one/actions/workflows/ci.yml)

## Start here (no coding needed)

**See it in one click:** [Day-One Explained](https://varunkumaruppula.github.io/day-one/) is
a guided web page about this project, written for people who don't code. It opens with a
one-minute tour, and every button, number and technical word explains itself. You can pick
a company and see how it spends each $100 of sales, watch Day-One find the mistakes hidden
in a slide deck, and try to sneak a wrong number past its checker. Each of the 25 tools has
its own hands-on demo, and you can click through all 25 one by one. Click any number to see
the report line it came from and the math, or press "Re-check every number" to have your
browser redo every sum. A "Built for real case teams" part shows views for partners,
analysts and new joiners, notes, sharing, a pilot plan and a page for the risk team. All
results are real runs on public SEC data, except the parts marked "sample data" or "Demo".

**No link handy?** Download this project and double-click `showcase/index.html`. It opens in
your web browser. There is nothing to install and nothing to type.

**In one sentence:** Day-One reads the yearly reports that US public companies file with the
government, compares each company with similar ones, and checks every number before a
person reads it.

## For technical readers

A Claude plugin and MCP server for consultants who work on US public companies. It turns
SEC filings into checked first drafts: a day-one cost diagnostic, a list of companies at
a turning point, a check of whether announced cost cuts really happened, a proofread of
every number in a slide deck, a fair baseline for a pay-for-results deal, and more. Every
number and quote is checked by code before a person reads it.

> Drafts for consultant review. Public SEC data only. Not investment advice.
> Inspired by the cost diagnostic agent described in BCG's report *Client Zero: Inside
> BCG's AI Transformation*. Not affiliated with BCG, and not BCG's method.
> Tools that need client data (Value Assurance, the intake checker, interviews, tenders)
> ship with made-up data for a fictional company, and every output says so.

```text
/day-one:diagnose CRM "Where are operating costs high versus software peers?"
/day-one:radar software "Which companies should a partner call first?"
dayone deckproof board_deck.pptx --run 962b6476e7e3
```

Built with Claude Code.

## What's inside

Twenty-five tools, grouped by what they help a firm do. Each is a command (`dayone ...`)
and a Claude tool, with its rules in a Markdown file under `method/` that experts own.

| Goal | Tool | What it does | Command |
|---|---|---|---|
| Win work | Turning Point Radar | Ranks companies by how strong their turning point is: new CEO or CFO, restructuring, write-down, activist stake, costs or margins slipping, a weak record on past cuts | `watch` |
| | First-meeting brief | One checked page before a partner's first meeting | `meeting-brief` |
| | Value at stake | Cost (a year), working capital (cash once) and margin, against peers | `stake` |
| | Public-sector scout | Government tenders that fit the offer, with a requirements checklist | `tenders` |
| Prove value | Promise vs. Proof | Did announced cost programs show up in the numbers, against peers, and last? | `proof` |
| | AI promise vs. proof | The same test for companies that said AI would make them more efficient | `proof --kind ai` |
| | Deal synergy check | Deal years, synergy figures given, and core cost after the deal | `proof --kind synergy` |
| | Fair baseline | Savings for a pay-for-results deal, with what peers did anyway taken out | `baseline` |
| | Value Assurance | Forecast, slippage flags and a weekly update for a transformation | `value` |
| Deliver faster | Kickoff pack | The first-week fact base for a cost, growth, pricing or M&A case | `kickoff` |
| | Deck Proof | Totals, growth rates, the same number on two slides, numbers against their source | `deckproof` |
| | Benchmark analyst | Any metric across companies for a year, with the spread and a chart | `ask` |
| | Headcount view | Employees, revenue and core cost per employee, announced cuts | `scan headcount` |
| | Data intake checker | Maps a client's trial balance to the taxonomy and ties it to the reported P&L | `intake` |
| | Issue tree to work plan | Checks an issue tree and lays out the work plan and data requests | `issue-tree` |
| | Expert interviews | Guides from hypotheses; checks a synthesis quotes the notes word for word | `interview-guide`, `check-synthesis` |
| Lead with insight | AI value index | AI talk, AI agents, R&D and cost change, ranked across a set | `scan ai_index` |
| | AI governance benchmark | Which AI risk and governance topics each 10-K covers | `scan ai_governance` |
| | Tariff exposure X-ray | Tariff discussion, figures and sourcing countries, from 10-Ks and 10-Qs | `scan tariffs` |
| | Restructuring atlas | Every cost program in five sectors and how it went against sector peers | `atlas` |
| | AI savings map | Savings ranges by function, from expert assumptions only (ships empty) | `levers` |
| Build the factory | Method-to-agent factory | An expert's plain-words method becomes a scanner, a skill and a test | `new-scanner`, `check-method` |
| | Company graph | Everything the toolkit knows about a company, linked to its sources | `graph` |
| | Quality gate | Every tool against known answers before a release | `gate` |
| | Case simulator | Practice cases from real filings, with checked answers | `case new`, `case check` |

The day-one cost diagnostic and its automatic checks (below) come from version 0.2.0.

## Real results

All on live SEC data as of 2026-12-08, saved in [examples](examples). Details and caveats
are in [RESULTS.md](RESULTS.md).

| Tool | Result |
|---|---|
| Turning Point Radar, 8 software companies | HubSpot first (score 8): the CEO stepped down on Nov 12, six weeks after a restructuring, with core cost 19.6 points above the others. Then Adobe and Workday (7 each) |
| Promise vs. Proof, same 8 | 13 cost programs since Dec 2022. Of the 7 that can be judged, Salesforce 2023 and Workday 2023 kept costs down against peers; HubSpot 2023 and Intuit 2024 showed no clear edge |
| Restructuring atlas, 5 sectors | 62 programs. Of the 29 with two full years after them, 17% kept costs down against sector peers and 48% held (counting late gains) |
| Fair baseline, Salesforce's 2023 program | A naive baseline counts $11.8B of savings over three years; taking out the peers' own fall leaves $8.8B. The $3.0B gap is what a pay-for-results deal would overpay |
| Value at stake, Salesforce | Receivables are 126 days at the year end but 65 on the average of four quarter ends; a year-end-only tool would more than double the cash prize |
| AI promise vs. proof | Of 3 companies whose AI-efficiency claims were followed by lower costs, 2 also ran a cost program at the same time; only ServiceNow's came without one |
| Deck Proof | All 6 planted errors found in a made-up deck, no false alarms; a deck written from the Salesforce run passed, and a copy with one wrong number was caught |
| Factory | A three-topic climate scanner, written in plain words, ran on 8 companies' 10-Ks with no new code |
| Quality gate | 20 of 20 known answers; the leadership classifier is right on 10 of 10 sentences |

## A real example: Salesforce against seven software peers

From Salesforce's 10-K for the fiscal year ending 2026-01-31 and its peers' latest 10-Ks
([report](examples/crm/report.html) · [memo](examples/crm/memo.md) ·
[workbook](examples/crm/benchmark.xlsx)):

| Line | Salesforce | Peer median | Best quartile | Gap |
|---|---|---|---|---|
| Sales and marketing | 34.5% of revenue | 27.9% | 27.3% | +6.6 pts, 2nd highest of 8 |
| Cost of revenue | 22.3% | 16.2% | 10.7% | +6.1 pts (needs normalizing for amortization) |
| General and administrative | 7.2% | 8.5% | 7.9% | below median |
| Operating margin | 20.1% | 13.7% | 24.7% | above median |

First-cut savings range: **$2.14B to $2.94B a year** (gap x revenue x addressable share,
with shares set in `method/sizing.md`). The company's own 10-K says: "We expect that sales
and marketing expenses may decrease as a percentage of revenues over time as we continue to
focus on leveraging our self-serve and partner-led channels and increasing our sales
productivity, which includes the use of AI and agents."

## Proof, not promises

| Check | Result |
|---|---|
| Tests | 160 passing, offline, on snapshots of real SEC data and small made-up filings |
| Quality gate | `dayone gate`: 20 of 20 known answers |
| Second source | All 224 numbers in the Salesforce run found again in the inline XBRL of the 15 filed 10-K documents: 224 match, 0 different |
| Leave one peer out | The sales and marketing gap stays above the median whichever peer is dropped: 4.1 to 6.9 pts |
| Planted errors in the example memo | 22 of 22 wrong numbers caught, 3 of 3 altered quotes, 1 of 1 false ranking, no false alarms |
| Reproducibility | A cold-cache run gives the same run ID (`962b6476e7e3`) and the same numbers |
| Evals | 12 cases with mocked tools built from real runs, including three for the new tools |

## Automatic checks and searches

| Command | What it does |
|---|---|
| `dayone crosscheck <run>` | Finds every number again in the filed 10-K's inline XBRL (the hand check, automated) |
| `dayone robustness <run>` | Drops each peer in turn and redoes each gap and sizing |
| `dayone radar <run>` | Lists the companies' 8-K Item 2.05 filings (exit or disposal costs) with quotes |
| `dayone search "AI agents" --run <run>` | The SEC's full-text search over the run's companies, with quotes |

None of these checks whether a company's own figures are right: that is the auditors' job.

## How it works

```text
Claude app chat   ·   Desktop app tasks   ·   Claude Code
            \               |               /
     day-one plugin: 15 skills, 2 subagents, hooks
                            |  MCP tool calls
     Day-One MCP server: 33 read-only tools, the same on every surface
                            |  allowlisted: sec.gov (and api.sam.gov, with a key)
   SEC EDGAR: company facts, XBRL frames, filing lists, 10-K, 10-Q and 8-K
                    documents, full-text search
```

One rule: Claude writes, code calculates, the server checks. Claude never does arithmetic.
Every number it writes carries a key such as `[r:stats.p0.sm_pct.target]`, and the
server checks numbers, quotes and highest-or-lowest claims against the saved run or study
(`verify_pack`, `verify_brief`). Results are saved as runs and studies with IDs, so a
draft can always be checked later. See [ARCHITECTURE.md](ARCHITECTURE.md) and
[DECISIONS.md](DECISIONS.md).

## Install

**Claude Code**, from this repository's marketplace:

```text
/plugin marketplace add varunkumaruppula/day-one
/plugin install day-one@varun-plugins
```

Before you start Claude Code, set `EDGAR_IDENTITY` to your name and email; the SEC asks
every automated client to identify itself. Tools that read only local files (Value
Assurance, intake, Deck Proof without a run) don't need it.

**Develop locally:**

```bash
uv sync
export EDGAR_IDENTITY="Your Name you@example.com"
uv run pytest                    # 160 tests, offline
uv run dayone gate               # known answers
claude --plugin-dir .            # load the plugin for one session
claude plugin validate .
```

**Claude app (chat):** deploy the server first ([deploy/README.md](deploy/README.md)),
replace the `mcpServers` entry in `.claude-plugin/plugin.json` with the one in
`deploy/mcp.remote.json`, zip the folder, then upload it from the Plugins page.

## Use it without Claude

```bash
uv run dayone run CRM --peer-set software --evidence --out examples/crm
uv run dayone watch --set software                      # Turning Point Radar
uv run dayone proof --set software                      # Promise vs. Proof
uv run dayone meeting-brief HUBS --set software         # first-meeting brief
uv run dayone kickoff CRM --case cost --set software    # kickoff pack
uv run dayone stake 962b6476e7e3                        # value at stake
uv run dayone baseline CRM --set software --base 2023-01-31
uv run dayone deckproof examples/deckproof/sample_deck.pptx --sources examples/deckproof/sample_sources.csv
uv run dayone ask rd --year 2025 --set software --chart rd.svg
uv run dayone scan tariffs --set retail
uv run dayone atlas
uv run dayone value examples/value/initiatives.csv examples/value/actuals.csv --company "Example Co." --made-up
uv run dayone gate
```

`scripts/refresh_examples.sh` reruns every example on live data.

## Run the evals

```bash
claude plugin eval . --runs 1 --ablation none --max-cost-usd 3   # quick check
claude plugin eval . --threshold 0.8 --max-cost-usd 20           # full, with baseline
```

## What's in the repo

| Path | What it is | Owner |
|---|---|---|
| `method/` | Taxonomy, sizing, peers, radar weights, proof rules, scanner words, stake, baseline, Value Assurance stages, intake rules, kickoff lists, tender rules, all in Markdown | Domain experts |
| `skills/`, `agents/`, `hooks/` | How Claude runs each workflow and writes the drafts | Product builder |
| `dayone/` | SEC client, engine, every tool, verification, reports, MCP server | Engineers |
| `gate/` | Known answers for the quality gate | Shared |
| `tests/`, `evals/` | Unit and integration tests; plugin evals | Shared |
| `examples/` | Real runs and studies; made-up data for client-data tools, labeled | |
| `scripts/` | Example builders, eval generator, backtest | |

## Limits

- US GAAP 10-K filers only. Banks, insurers, real estate companies and IFRS filers are
  declined with the reason.
- Scanners count what companies say, not what they do. A verdict shows what happened
  against peers, not why.
- Company-specific XBRL tags aren't in the SEC's standard data, so those lines are
  flagged, never guessed.
- The AI savings map computes nothing until an expert fills in its assumptions.
- Live tender search needs a SAM.gov API key in `SAM_API_KEY`.
- Savings ranges and baselines are first cuts that depend on stated assumptions.

Read [SYSTEM_CARD.md](SYSTEM_CARD.md) for intended use and failure modes, and
[SECURITY.md](SECURITY.md) for the threat model.

## License

MIT. See [LICENSE](LICENSE).
