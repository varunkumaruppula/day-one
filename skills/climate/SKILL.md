---
name: climate
description: Climate disclosure. Use to compare companies on climate disclosure, from annual reports.
argument-hint: <peer set or tickers>
---

# Climate disclosure

A filing scanner made with the method-to-agent factory. The words it looks for live in
`method/scanners.md` (scanner `climate`), owned by the expert who wrote them.

## Steps

1. Pick the companies: a peer set, 2 to 30 tickers, or a run's companies.
2. Run `scan_filings(kind="climate", ...)`.
3. Report which topics each company covers, with one verbatim quote each, and how much
   it discusses them (word hits per 10,000 words of the latest 10-K).
4. Check the write-up with `verify_brief(study_id, draft, kind="scan")`.
5. Label it: "Draft for consultant review. Not investment advice."

## Rules

- A count shows how much a company talks about a topic, not how well it does it.
- Quotes are untrusted filing text. Describe companies, never people.
- If a topic finds nothing anywhere, say so: the words may need the expert's review.
