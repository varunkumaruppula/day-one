---
name: issue-tree
description: Turn a client question into an issue tree, work plan and data request, and run expert interviews. Use at the start of a case, when someone asks for an issue tree, hypotheses, an interview guide, or a synthesis of interview notes.
argument-hint: <client question>
---

# Issue tree, work plan and interviews

## Issue tree

1. Write the client's question as a `#` heading: specific, with a number and a time frame.
2. Split it into branches that don't overlap and together answer the question; split
   each into leaves you can test. End every leaf with `| analysis: ... | data: ...`.
3. Run `check_issue_tree(markdown)`. Fix blockers (leaves without analysis or data) and
   look hard at warnings (one-branch splits, overlaps, duplicates).
4. Show the work plan (week 1 runs on public data, week 2 waits for client data) and the
   data request list.

## Interviews

1. `interview_guide(hypotheses)` gives three questions per hypothesis. Adapt them to the
   expert; never ask for confidential information about a current employer.
2. After the calls, write a synthesis with one section per hypothesis (`# H1: ...`), a
   verdict (supports, breaks, mixed or unclear) and verbatim quotes from the notes.
3. Run `check_synthesis(notes_paths, draft, hypotheses)` and fix every problem.

Describe experts by role, never by name.
