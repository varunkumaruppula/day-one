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
