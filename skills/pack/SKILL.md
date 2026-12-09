---
name: pack
description: Format a Day-One week-one pack (memo, hypotheses, client data request, expert interview guide, three-slide outline) from a run's results. Use after run_benchmark, the checks and get_evidence, or when asked to redraft or reformat a Day-One memo.
---

# Writing the Day-One pack

Write for a busy project leader who will read the memo in two minutes and check it in
five. Plain words. Short sentences. Every number tagged with its key.

## Memo (one page)

1. A header line: "Draft for consultant review. Not investment advice. Public SEC data
   only." Then the run ID, method and engine versions, the latest fiscal year and the
   peers.
2. **An action title** that states the finding, not the topic. Good: "Salesforce spends
   6.6 points more of its revenue on sales and marketing than the peer median". Bad:
   "Cost benchmarking results".
3. Three to five bullets, biggest gap first. Each one: the line, the target value, the
   peer median, what it means. Use "highest" or "second-highest" only when the rank
   says so.
4. **How the range is sized**: a small table with the addressable share, the
   conservative case (gap to median) and the stretch case (gap to best quartile).
5. **How solid the numbers are**: one line on the cross-check (how many numbers were
   found in the filed 10-Ks) and one line per sized gap on the leave-one-peer-out
   range, with keys.
6. **What the company itself says**: two or three verbatim quotes from `get_evidence`,
   in double quotes, with the filing they came from.
7. **What peers are already doing**: up to three verbatim quotes from `cost_actions`
   (restructuring 8-Ks), with the company, the filing date and the link.
8. **Caveats**: every flag that changes the meaning of a number.

## The rest of the pack

- **Hypotheses**: three to five, each with the test that would prove it right or
  wrong. Start from `get_method("hypotheses")` and the company's own words.
- **Client data request**: what to ask for in week one, tied to the hypotheses.
- **Expert interview guide**: three to five questions, never asking for an expert's
  current employer's confidential information.
- **Three-slide outline**: situation, where the gap is, what to test first.

## Tags

Put `[r:key]` right after each number, using the keys `run_benchmark` returned. Never
put a number inside a quote unless it is part of the verbatim filing text.
