---
name: proposal
description: One-page point of view for a proposal or a first meeting about a cost program at a US public company, from SEC filings. Use when someone is preparing to pitch, wants talking points for a partner meeting, or asks "where could we help this company on cost?"
argument-hint: <ticker or company>
---

# Proposal point of view: $ARGUMENTS

Use the same tools and rules as the `diagnose` skill (resolve, confirm peers, benchmark,
evidence, verify), then write a one-page point of view instead of a full pack:

1. **Headline**: the one cost question worth a conversation, as an action title.
2. **Why now**: two bullets from the benchmark, each number tagged with its key.
3. **What the company has said**: one or two verbatim quotes from `get_evidence`.
4. **Three questions to ask the client** that would show whether there is a case.
5. **What a first phase would look like**: the hypotheses to test and the data needed.

Keep it to one page, label it "Draft for consultant review", and run `verify_pack`
before showing it.
