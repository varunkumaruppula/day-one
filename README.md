# Day-One Cost Diagnostic

[![ci](https://github.com/varunkumaruppula/day-one/actions/workflows/ci.yml/badge.svg)](https://github.com/varunkumaruppula/day-one/actions/workflows/ci.yml)

A Claude plugin and MCP server that turns a company name into a sourced, day-one cost
diagnostic built from SEC filings, and checks every number before a person reads it.

> Drafts for consultant review. Public SEC data only. Not investment advice.
> Inspired by the cost diagnostic agent described in BCG's report *Client Zero: Inside
> BCG's AI Transformation*. Not affiliated with BCG, and not BCG's method.

```text
/day-one:diagnose CRM "Where are operating costs high versus software peers?"
```

In about five seconds from a cold start, you get a peer benchmark, a sized savings range,
verbatim evidence from the 10-K, hypotheses, a client data request, an expert interview
guide and a three-slide outline. You also get an Excel workbook with live formulas and an
HTML report where every number links to its filing.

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

Every result below is reproducible from this repo. Details are in [RESULTS.md](RESULTS.md).

| Check | Result |
|---|---|
| Tests | 45 passing, offline, on snapshots of real SEC data |
| Planted errors in the example memo | 22 of 22 wrong numbers caught, 3 of 3 altered quotes, 1 of 1 false ranking, no false alarms on the clean memo |
| The same errors without source tags | Only 12 of 22 caught, which is why every number must carry a tag |
| Workbook formulas against the engine | Recalculated in LibreOffice: every check cell says OK |
| Reproducibility | A cold-cache run gives the same run ID (`962b6476e7e3`) and the same numbers |
| Backtest | As of 2023-01-03, the day before Salesforce's restructuring 8-K, its sales and marketing ran 15.6 points above the peer median. It fell 10.2 points by fiscal 2026, the largest drop in the set. Across the 8 companies, the gap then and the change since have a rank correlation of -0.90 (small sample; see caveats) |
| Speed | Cold cache: 2.6 s for the benchmark, 5.3 s including the 10-K evidence. Warm: under 1 s |
| Official validator | `claude plugin validate`: passed |

## How it works

```text
Claude app chat   ·   Desktop app tasks   ·   Claude Code
            \               |               /
             day-one plugin: skills, subagents, hooks
                            |  MCP tool calls
        Day-One MCP server (read-only tools, same for every surface)
   resolve_company · propose_peers · run_benchmark · get_evidence
          get_method · verify_pack · get_report_link
                            |  allowlisted: sec.gov only
          SEC EDGAR: company facts (XBRL) and 10-K filings
```

One rule: Claude writes, code calculates, the server checks. Claude never does arithmetic;
every number it writes carries a key such as `[r:stats.p0.sm_pct.target]`, and
`verify_pack` checks numbers, quotes and highest-or-lowest claims against the run. Chat
ignores hooks and subagents, so the checks live in the server, where they run on every
surface. See [ARCHITECTURE.md](ARCHITECTURE.md) and [DECISIONS.md](DECISIONS.md).

## Install

**Claude Code**, from this repository's marketplace:

```text
/plugin marketplace add varunkumaruppula/day-one
/plugin install day-one@varun-plugins
```

Before you start Claude Code, set `EDGAR_IDENTITY` to your name and email (for example
`setx EDGAR_IDENTITY "Jane Doe jane@example.com"` on Windows, then open a new terminal);
the SEC asks every automated client to identify itself.

**Develop locally:**

```bash
uv sync
export EDGAR_IDENTITY="Your Name you@example.com"
uv run pytest                    # 45 tests, offline
claude --plugin-dir .            # load the plugin for one session
claude plugin validate .
```

**Claude app (chat):** chat loads a plugin's skills and remote servers only. Deploy the
server first ([deploy/README.md](deploy/README.md)), replace the `mcpServers` entry in
`.claude-plugin/plugin.json` with the one in `deploy/mcp.remote.json` (your URL), zip the folder, then upload it from the Plugins page.

## Use it without Claude

```bash
uv run dayone run CRM --peer-set software --evidence --out examples/crm
uv run dayone run CRM --peer-set software --as-of 2023-01-03     # point in time
uv run dayone verify 962b6476e7e3 examples/crm/memo.md
uv run dayone audit 962b6476e7e3 --n 30                          # hand-check sample
```

## Run the evals

Nine cases with mocked tools built from real runs: slash command, plain-language
question, waiting for peer confirmation, a bank (must decline), an IFRS filer (must
decline), retail with combined SG&A, prompt injection inside filing text, an excluded peer,
and a failed verification that must be fixed.

```bash
claude plugin eval . --runs 1 --ablation none --max-cost-usd 3   # quick check
claude plugin eval . --threshold 0.8 --max-cost-usd 20           # full, with baseline
```

## What's in the repo

| Path | What it is | Owner |
|---|---|---|
| `method/` | Taxonomy, sizing rules, peers, hypotheses, data requests, interview guide, all in Markdown | Domain experts |
| `skills/`, `agents/`, `hooks/` | How Claude runs the workflow and writes the pack | Product builder |
| `dayone/` | SEC client, engine, evidence, verification, reports, MCP server | Engineers |
| `tests/`, `evals/` | Unit and integration tests; plugin evals | Shared quality gate |
| `examples/` | Real runs: Salesforce now, Salesforce as of 2023-01-03, Target | |
| `scripts/` | Backtest, planted-error test, fixtures, eval generator | |

## Limits

- US GAAP 10-K filers only. Banks, insurers, real estate companies and IFRS filers are
  declined with the reason.
- Company-specific XBRL tags aren't in the SEC's standard data (Workday and Intuit tag cost
  of revenue that way), so those lines are flagged, never guessed.
- Savings ranges are first cuts that depend on stated assumptions, not commitments.

Read [SYSTEM_CARD.md](SYSTEM_CARD.md) for intended use and failure modes, and
[SECURITY.md](SECURITY.md) for the threat model.

## License

MIT. See [LICENSE](LICENSE).
