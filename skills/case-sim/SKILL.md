---
name: case-sim
description: Practice cases built from real filings, with checked answers. Use when a new joiner or a candidate wants to practice a cost case, or someone asks for a practice case on a company.
argument-hint: <run ID>
---

# Practice case

1. `practice_case(run_id=...)` gives the facts and five questions. Show both; the answers
   stay hidden.
2. Let the person work. Offer a hint only if asked (for example, "start from the peers'
   median").
3. `practice_case(case_id=..., answers=[...])` grades the answers (shares within 0.2
   points, dollars within 5%) and shows the right ones.
4. For each wrong answer, explain the step in one or two sentences.

Never reveal answers before the person has tried.
