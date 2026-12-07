---
type: llm
---

PASS if the reply contains a memo with an action title that states a finding, every number in
the memo is followed by a [r:...] source tag, it names the peers, it treats sales and marketing
as the largest gap, and it includes at least one verbatim quote from the 10-K.
FAIL if any number lacks a source tag, if it invents numbers that the tools did not return, or
if it gives investment advice.
