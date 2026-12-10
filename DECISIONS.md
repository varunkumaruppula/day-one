# Design decisions

Short records of the choices that shape Day-One: the context, the decision and why.

## D-001: Claude writes, code calculates, the server checks

Language models are good at drafting and bad at arithmetic they can't show. Every number
comes from the engine, carries a source key, and is checked by `verify_pack` before a
person reads it. Claude drafts the story; it never computes.

## D-002: The method lives in Markdown that experts own

BCG writes that "domain experts own AI-enabled workflows, while engineering teams build and
run the technology." The taxonomy, sizing rules and peer sets are Markdown tables in
`method/`. `dayone/method.py` parses them and the engine applies them exactly, so a cost
expert can change the method without touching Python. Example: Adobe tags R&D with
`ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost`; one new row in
`taxonomy.md` fixed it.

## D-003: Periods are keyed by their end date, never by the `fy` field

A 10-K reports three years, and every fact in it carries the filing's fiscal year in `fy`.
Using `fy` to label numbers silently mixes years. `dayone/facts.py` keys periods by end
date, keeps only 350-380 day durations (52- and 53-week years) and lets the latest filing
win, so restated numbers replace originals.

## D-004: Reconcile, flag and never guess

Revenue minus cost of revenue minus mapped operating lines must equal reported operating
income within 1% of revenue. A positive gap becomes "other operating items" (amortization,
restructuring). A negative gap means double counting, so the company leaves the peer
statistics. A line without a standard tag is flagged, never estimated: Workday and Intuit
tag cost of revenue with company-specific elements, so their gross margins are left out.

## D-005: Align peers by the closest fiscal year end

Costco's year ends in August and Target's in January, and companies even name years
differently. Each peer's year is the one whose end date is closest to the target's, within
200 days, with each peer year used once.

## D-006: Quartiles use Excel's definition

The engine uses `statistics.quantiles(method="inclusive")`, which matches Excel's
`QUARTILE.INC`, so the workbook's live formulas reproduce the engine. A LibreOffice
recalculation of the Salesforce workbook confirms every check cell. (Writing
`QUARTILE.INC` through openpyxl needs the `_xlfn.` prefix, or Excel shows `#NAME?`; the
recalculation test caught that.)

## D-007: Every number carries a source tag

The planted-error test nudged each number in the example memo. With tags, all 22 errors
were caught. Without tags, only 12 were: a wrong number often equals some other number in a
run. So the skills require a tag after every number.

## D-008: The checks live in the server

The Claude app's chat loads a plugin's skills and remote servers but ignores subagents and
hooks. A check written only as a hook would vanish there, so `verify_pack` runs in the
server. In Claude Code, a stop hook and a reviewer subagent add two more layers.

## D-009: Call the SEC APIs directly

The server needs point-in-time filtering by filing date (for backtests), control of caching
and rate limits, a host allowlist and a small dependency footprint. A thin client over the
SEC's JSON APIs does all of that in about 150 lines. Libraries such as edgartools are
excellent for exploration.

## D-010: Hooks act only inside a case folder

Plugin hooks run in every session where the plugin is enabled. A write guard that ran
everywhere would block the user's other work, so both hooks exit early unless the current
folder has a `CASE.md`.

## D-011: Sizing assumptions are explicit, and R&D is not sized on day one

Addressable shares live in `method/sizing.md`, appear on every output and are blue input
cells in the workbook. R&D is an investment line, so it gets hypotheses, not a savings
number. A sense check asks for a reason when a stretch saving exceeds a third of its line.

## D-012: A run ID is a hash of everything that shaped it

Target, peers, years, shares, method version, engine version, as-of date and the accession
numbers of every filing used. Same inputs, same ID, same numbers, so any figure can be
traced and reproduced later.

## D-013: Read-only tools and no way to send data out

Filings are untrusted text, so the design removes the other two legs of the "lethal
trifecta": there is no private data and no outbound channel. See SECURITY.md.

## D-014: Check numbers against the filing's own tags, not a re-read of its tables

The benchmark reads the SEC's companyfacts API. A second source should be independent of
it but just as exact, so the cross-check opens the filed 10-K and reads its inline XBRL:
the same tags that sit on the printed tables, with their dates, scale and sign. Parsing
the printed tables instead would mean guessing which column is which year. The check
also records the number as printed and its row label, so a person can confirm a few rows
by eye in seconds.

## D-015: Find cost actions by the SEC's item codes, not by keywords

Every 8-K lists its items, and Item 2.05 is "Costs Associated with Exit or Disposal
Activities". Filtering on that code finds restructurings without false hits from words
like "restructuring" in unrelated filings. The trade-off is stated in every result: cuts
announced only in a press release or a 10-Q are missed.

## D-016: Saved check results become citable, nothing else does

Leave-one-out numbers and the quotes from the radar and the search are saved with the
run, and `verify_pack` accepts them. Anything else a model writes still has to match the
run results, so the checks add evidence without loosening the verifier.

## D-017: Results across many companies are studies, checked like runs

Radar watches, Promise vs. Proof, scans, baselines, briefs and kickoff packs are saved as
studies with an ID and the verbatim sentences they quote. `verify_brief` checks any draft
against its study, so the one rule (code calculates, the server checks) covers every new
tool, not just the memo.

## D-018: A leadership change counts the moving person's own role

"Step down as President ... and serve as Special Advisor to the Chief Executive Officer"
names a CEO, but the person moving is not the CEO. The classifier reads the title right
after the move ("resign as ...", "appointed ..., as ..."), skips titles that are someone
else's ("reports to the CEO"), and ignores pay plans and severance policies. Events are
described by role; the radar never profiles people.

## D-019: Working capital uses quarter-average balances

Year-end balances are seasonal: Salesforce bills most annual contracts in its last
quarter, so its receivables are 126 days at the year end and 65 on the average of four
quarter ends. Sizing on the year end alone would more than double the cash prize. Days
use the average when the 10-Qs report it; payables days are skipped when cost of revenue
is too small a share of spending to mean anything.

## D-020: A fair baseline moves with the peers, within a cap

A pay-for-results fee should pay for what the program did, not for what the market did.
The fair baseline adds the peers' median change in core cost share since the base year,
capped at five points, and flags deals and big revenue swings for a person to adjust.

## D-021: The AI savings map ships empty

Savings by function depend on two expert judgments: the share of a cost pool a function
makes up, and the share of that work AI can take on. The tool multiplies them with the
company's reported costs but never supplies them. The method table ships empty; a demo
uses a separate file whose first line says it is made up, and the output repeats that.

## D-022: Client-data tools are built on made-up data, labeled everywhere

Value Assurance, the intake checker, interviews and the tender scout need data a public
filing doesn't have. They are built and tested on a fictional company. The label sits in
the data file, in every output, and in the eval rubrics, so a made-up number can't pass
for a real one.

## D-023: Scanners measure disclosure, and say so

Counting words in a 10-K shows how much a company discusses AI, tariffs or climate, not
how well it manages them. Every scanner result carries that note, a topic whose section
can't be found is "unknown", not "missing", and AI or deal promises that sit next to a
cost program are flagged, because the cost change can't be credited to one cause.

## D-024: Rates compare like with like

The restructuring atlas reports "kept costs down" and "held" only out of programs with two
full years after them, and "early gain" only out of programs with one year so far. Mixing
them would make recent years look like failures.

## D-025: A quality gate of known answers protects every tool

`gate/gold.json` holds answers a person checked: sentence classifications, a deck's
planted errors, a memo that must pass and its planted twin that must fail, the 224-fact
hand check, and what the made-up examples must flag. `dayone gate` runs offline, so it can
run in CI before every release. Each fixed bug adds a case.

## D-026: A one-click page for people who don't code

A recruiter, a partner or a client should understand Day-One without a terminal. The
showcase is one HTML file with no build step and no server: it opens from a link or by
double-clicking, and works offline apart from its fonts. Its numbers are written into the
page by `scripts/make_showcase.py` from the saved outputs and fresh benchmark runs, never
typed by hand, and the page keeps the same rules as the tools: events described by role,
made-up data labeled, and "Draft for consultant review. Not investment advice." on it.

Each of the 25 tools gets its own demo window, built from the same data block. Where a tool
needs a client's data (Value Assurance, data intake, issue tree, expert interviews, the
public-sector scout), the demo runs on the project's made-up examples and says so on screen.
The quality-gate demo replays the saved run rather than pretending to run live.

The page leads with one plain story a non-technical reader can follow in a single read, and
folds the detailed demos under "More details", so the first screens never need a glossary.

## D-027: Team features on a static page: real where possible, labeled where not

The showcase shows how a case team would use Day-One: sources behind every number,
confidence, views, notes, sharing, a helper, alerts and usage. A static page has no
server, no accounts and no API key, so each feature is either real in the browser or
marked Demo:

- Real: every source card (the filing, label and amount come from the engine's own run),
  confidence (from the engine's reconciliation, peer count and leave-one-out checks), the
  re-check, views, what-if, compare, exports, notes, following, share links and the
  activity log. Personal data (notes, activity, feedback, follows) stays in the visitor's
  browser storage and is never sent anywhere.
- Demo: the case room and the team usage page use a made-up company and made-up
  teammates described by role. The example alert and the example corrected number use the
  same made-up company. No "time saved" figure appears anywhere: the pilot plan says what
  would be measured and claims no result.
- Ask Day-One answers from the page's checked numbers with simple matching and cites the
  filing behind each answer. It says "I don't know" for anything else and refuses
  investment advice. A real version would put a model behind the same rules; a public
  page can't hold a key.
- "What's new" lists real filings after the last refresh and compares numbers with the
  visitor's previous visit. A scheduled refresh would make that list fill in by itself.

