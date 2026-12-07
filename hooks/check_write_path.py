"""PreToolUse hook: inside a case folder, Claude may write only to outputs/ and CASE.md.

Plugin hooks run in every session where the plugin is on, so this guard does nothing
unless the current folder has a CASE.md. Standard library only.
"""

import json
import sys
from pathlib import Path


def decide(event: dict) -> dict | None:
    case_dir = Path(event.get("cwd", ".")).resolve()
    if not (case_dir / "CASE.md").exists():
        return None
    raw = event.get("tool_input", {}).get("file_path", "")
    target = (case_dir / raw).resolve() if raw else case_dir
    allowed = target == case_dir / "CASE.md" or (case_dir / "outputs") in target.parents
    if allowed:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "Day-One writes only to outputs/ and CASE.md in a case "
            "folder.",
        }
    }


if __name__ == "__main__":
    decision = decide(json.load(sys.stdin))
    if decision:
        print(json.dumps(decision))
