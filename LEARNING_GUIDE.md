# Learning guide: own this project before you show it

This guide is for you, the builder. Interviewers will ask about any line of this repo.
Work through it once, and you will be able to explain every part in your own words.

## Day 1 (2 hours): run it and read it

1. `uv sync`, set `EDGAR_IDENTITY`, then `uv run pytest` (157 tests) and
   `uv run dayone gate` (20 known answers). All should pass.
2. `uv run dayone run CRM --peer-set software --evidence`. Open the HTML report and the
   workbook. Change an addressable share on the Assumptions sheet and watch the Sizing sheet.
3. Read the code in this order, about 15 minutes each:
   `facts.py` (period selection), `engine.py` (reconcile, align, stats, sizing),
   `verify.py` (the three checks), `evidence.py` (MD&A extraction), `crosscheck.py`
   (finding each number in the filed 10-K), `search.py` (restructuring 8-Ks and phrase
   search), `service.py` (orchestration), `server.py` (the MCP tools).
4. Run the checks on the same run: `crosscheck`, `robustness`, `radar --years 4`, and
   `search "AI agents" --run <id> --forms 10-K --years 1`. Open one viewer link from
   crosscheck.csv and find the number by eye.
5. Read `DECISIONS.md`. For each decision, say out loud why the alternative is worse.

## Day 2 (3 hours): change it yourself

- Add a metric: revenue growth over the last year. Write the test first.
- Add a peer set for payments companies to `method/peers.md` and run it.
- Break something on purpose: put one tag in two taxonomy buckets and watch the
  reconciliation flag the double count.

## Day 3 (4 to 6 hours): build one tool yourself

Version 0.3.0 was built with Claude Code, including the working-capital view in
`stake.py`. So your own proof has to be something new. Pick one, build it end to end, and
record the hours in RESULTS.md:

- **A new value lever:** capital intensity (capex / revenue) against peers in `stake.py`,
  with its share in `method/stake.md`, a test and a gate case.
- **A new sector:** add a payments peer set to `method/peers.md`, run the atlas and the
  radar on it, and write up one real finding with `verify_brief`.
- **A new scanner, with the factory:** `dayone new-scanner` with topics you choose (for
  example cybersecurity incidents), tune the words on real 10-Ks until the quotes are
  right, and add a known answer to `gate/gold.json`.

This part is yours from start to finish, and it is the best story you can tell.

## Day 4 (2 hours): the 0.3.0 tools in plain words

Run each once on the examples and explain it to a friend in two sentences:

- **Radar** (`dayone watch --set software`): "It reads every 8-K and scores who is at a
  turning point. HubSpot came first: new CEO six weeks after a restructuring."
- **Promise vs. Proof** (`dayone proof --set software`): "It checks if announced cuts
  showed up in core cost against peers. Salesforce 2023 did; HubSpot 2023 didn't."
- **Fair baseline** (`dayone baseline CRM --set software --base 2023-01-31`): "If peers'
  costs fell too, that part isn't the program's work. For Salesforce it's $3.0B of $11.8B."
- **Value at stake** (`dayone stake 962b6476e7e3`): "Year-end receivables look huge for a
  company that bills annually; the four-quarter average is fair."
- **Deck Proof** (`dayone deckproof examples/deckproof/sample_deck.pptx --sources
  examples/deckproof/sample_sources.csv`): "It adds up every table and recomputes every
  growth rate. It found all six planted errors."
- **Scans** (`dayone scan ai_index --set software`): "They count what companies say in
  their 10-Ks. That is disclosure, not performance."
- **Gate** (`dayone gate`): "Known answers every release must reproduce."

## Thirteen questions you will be asked, and the honest answers

1. **Who built this?** "I built it with Claude Code, which is how the AI Factory builds. I
   designed the workflow and the checks, reviewed the modules, worked out the bugs with
   Claude, and built [your Day 3 tool] myself." Make the last part true before you say it.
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
10. **What would you build next?** Using the filing's own XBRL (which `crosscheck.py`
    already reads) to fill custom tags such as Workday's cost of revenue, proxy
    statements for board oversight of AI, live SAM.gov search, and a Slack entry point.
11. **How do you know the numbers were read right?** A second source: `crosscheck` finds
    every number again inside the filed 10-K's own tags. 224 of 224 matched. It checks
    the reading, not the company's accounting.
12. **Isn't the peer set cherry-picked?** Leave one peer out: the sales and marketing gap
    stays between 4.1 and 6.9 points whichever peer is dropped. Cost of revenue is
    flagged fragile because only five peers report it.
13. **How do you know a new tool works?** Each has tests on made-up inputs, a real run in
    `examples/`, and a known answer in the quality gate. When a real run showed a bug (a
    "special advisor to the CEO" counted as a CEO change), the fix came with a test and a
    gate case so it can't come back.

## Rules

Public data only. Never use any employer's or client's data or code. Describe the project
as a prototype on public data, built with Claude Code. Made-up data stays labeled. Report
only results you have measured.
