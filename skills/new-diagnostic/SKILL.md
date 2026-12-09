---
name: new-diagnostic
description: Method-to-agent factory. Use in Claude Code when an expert wants to turn a method written in plain words into a new Day-One tool (a filing scanner, with its skill and test), or wants their method files checked.
argument-hint: <scanner-name>
---

# Method to agent: $ARGUMENTS

An expert describes what to look for in plain words; the factory turns it into a tested
tool with no new code.

1. Agree the topics with the expert: for each, a short name and the words that signal it
   (comma-separated; a short capitalized word like AI matches only in capitals).
2. Run:
   `dayone new-scanner $ARGUMENTS --title "<what it compares>" --topic "name: word, word" ...`
   It adds rows to `method/scanners.md`, writes `skills/$ARGUMENTS/SKILL.md` and
   `tests/test_scanner_$ARGUMENTS.py`.
3. Run the new test, then `dayone check-method` to confirm every method file is usable.
4. Try it on a peer set: `dayone scan $ARGUMENTS --set software`. If a topic finds
   nothing anywhere, show the expert and adjust the words.
5. Add a known answer to `gate/gold.json` once the expert has checked a result, so the
   quality gate protects it.

For a new diagnostic that needs new math (not just words), add one engine function in
`dayone/`, a method file the experts own, one skill and tests, the way `stake.py` and
`baseline.py` are built.
