"""Stop hook: Claude can't finish while a memo in outputs/ fails verification.

Acts only in a folder that has a CASE.md. Uses the same rules as the verify_pack tool
(dayone.verify, which needs only the standard library) on the run stored in the plugin's
data folder. Standard library only.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.environ.get("CLAUDE_PLUGIN_ROOT", str(Path(__file__).parent.parent)))
from dayone.verify import check_draft  # noqa: E402


def problems_in(case_dir: Path, data_dir: Path) -> list[str]:
    found = []
    for memo in sorted((case_dir / "outputs").glob("*/memo.md")):
        run = data_dir / "runs" / memo.parent.name
        results = run / "benchmark.json"
        if not results.exists():
            found.append(f"{memo}: no stored run {memo.parent.name}")
            continue
        corpus = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted((run / "evidence").glob("*.mda.txt"))
        )
        report = check_draft(
            json.loads(results.read_text(encoding="utf-8")),
            memo.read_text(encoding="utf-8"),
            corpus,
        )
        found += [
            f"{memo.name}: {p['type']} {p['text']!r} ({p['detail']})" for p in report["problems"]
        ]
    return found


if __name__ == "__main__":
    event = json.load(sys.stdin)
    case_dir = Path(event.get("cwd", "."))
    if event.get("stop_hook_active") or not (case_dir / "CASE.md").exists():
        sys.exit(0)  # don't loop, and act only inside a case folder
    data_dir = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or Path.home() / ".dayone")
    problems = problems_in(case_dir, data_dir)
    if problems:
        print(
            json.dumps(
                {"decision": "block", "reason": "Fix before finishing: " + "; ".join(problems[:10])}
            )
        )
