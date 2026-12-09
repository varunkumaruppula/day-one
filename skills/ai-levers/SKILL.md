---
name: ai-levers
description: AI savings map, by function, for a company in a Day-One run. Use when someone asks where AI agents could cut a company's costs, or how big the AI opportunity is by function.
argument-hint: <run ID> [assumptions file]
---

# AI savings map

`ai_savings_map(run_id, assumptions_path?)` multiplies the company's reported cost pools
by two expert judgments per function: the share of the pool that function's work makes
up, and the share of that work AI could take on.

## The rule that matters

**Never invent the two shares.** They come only from an assumptions table with a source
for every row: `method/levers.md` (ships empty) or a file the expert gives. If the table
is empty, say so and ask who owns the assumptions; don't fill it in, and don't estimate
"typical" numbers in chat either.

For a demo, `examples/levers/assumptions_made_up.md` is labeled made up; any output from
it must carry that label.

## Steps

1. Run the tool. Report the skipped rows and why.
2. Show ranges by function and the total, as a share of revenue too.
3. Say it is a range to test with the client, not a forecast, and that the cost pools
   are from the filing while the shares are the table's.
