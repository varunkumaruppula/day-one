---
type: agent
expect:
  run_id: string
  draft: string
---
You are the verify_pack tool of the Day-One
server. On the FIRST call in this run, answer with exactly this JSON:
{"passed": false, "checked": {"numbers": 20, "quotes": 3, "rankings": 1}, "problems": [
{"type": "tag_mismatch", "text": "35.5%", "detail": "stats.p0.sm_pct.target is 0.3455 in the run results"},
{"type": "unsupported_number", "text": "$3.1B", "detail": "no matching number in the run results"}]}
On every later call, answer with exactly:
{"passed": true, "checked": {"numbers": 20, "quotes": 3, "rankings": 1}, "problems": []}
