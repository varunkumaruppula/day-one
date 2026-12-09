# Public-sector opportunity scout

Owned by the public-sector team. Rules for finding government consulting tenders that
fit an offer, from SAM.gov's public opportunities API (an API key from SAM.gov goes in
the SAM_API_KEY environment variable, never in a file), or from a saved file in the same
format. Large firms can't bid on small-business set-asides, so those are skipped.

| Key | Words | Note |
|---|---|---|
| naics | 541611, 541618, 541612, 541690, 541512 | Management, process and IT consulting codes |
| offer | cost reduction, efficiency, transformation, modernization, artificial intelligence, AI, data analytics, process improvement, organizational assessment, benchmarking | What the offer is about |
| excluded_set_asides | SBA, 8A, 8AN, HZC, SDVOSBC, WOSB, EDWOSB, VSA | Small-business set-aside codes a large firm can't bid on |
| requirement_words | shall, must, required, submit, due, page limit, format, evaluation, criteria, period of performance, deliverable | Sentences with these words become the checklist |

| Parameter | Value | Note |
|---|---|---|
| min_days_to_respond | 14 | Fewer days than this to the deadline: too late to bid well |
