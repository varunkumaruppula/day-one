---
name: deckproof
description: Check every number in a slide deck before it goes to a client or partner. Use when someone shares a .pptx and asks to check it, proof it, or make sure the numbers add up.
argument-hint: <path to .pptx> [run ID]
---

# Deck Proof

`check_deck(path, run_id?, sources_csv?)` reads the deck and finds:

- totals in tables that don't add up, and pie charts that don't add to 100%,
- growth rates that don't match their two numbers ("grew 12% from $1,000M to $1,150M"),
- the same metric and year with two different values on two slides,
- slides with numbers but no "Source:" line,
- with a run ID, numbers that aren't in that Day-One run; with a source CSV
  (metric, year, value, unit), numbers that don't match it.

## Steps

1. Run `check_deck`. Use the run ID if the deck was built from a Day-One run.
2. Report errors first, slide by slide, each with what the deck says and what it should
   say. Then warnings.
3. Don't edit the deck unless asked. If asked, change only the flagged numbers, then run
   the check again.

Deck Proof checks arithmetic and consistency. It can't tell whether a number is the
right one to show; say so when the deck passes.
