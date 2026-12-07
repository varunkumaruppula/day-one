---
name: new-diagnostic
description: Scaffold a new Day-One diagnostic module (for example working capital or procurement) that reuses the shared base. Use in Claude Code when someone wants to add a new diagnostic to the Day-One plugin.
argument-hint: <module-name>
---

# Scaffold a new diagnostic: $ARGUMENTS

The shared base already exists: the SEC client and cache, run storage, verification,
reports and the eval harness. A new module adds method files, one engine function, one
skill and a few eval cases. Create these stubs, then stop and show the user what to
fill in.

1. `method/$ARGUMENTS.md`: a Markdown table of the metrics (key, name, formula, XBRL
   tags in order of preference) plus a short "how to read it" section. Domain experts
   own this file.
2. `dayone/modules/<name>.py`, where `<name>` is the module name with hyphens turned into
   underscores (`working-capital` becomes `working_capital`): one pure function that takes a company's facts and
   returns the metrics, with a docstring that states each formula. No network calls.
3. `tests/test_<name>.py`: one golden test on a small fixture and one failing test
   that describes the next behavior to build.
4. `skills/$ARGUMENTS/SKILL.md`: the workflow, reusing `run_benchmark`-style keys and
   `verify_pack`.
5. `evals/$ARGUMENTS-basic/prompt.md` with a `tool_used` grader and an `llm` grader.

Then list the files, explain what each needs, and remind the user to record how many
hours the module takes in `RESULTS.md`: that number shows what the shared base saves.
