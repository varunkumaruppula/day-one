"""Planted-error test: how many deliberate mistakes does verify_pack catch?

Starts from a memo that passes, plants one error at a time, and counts detections:
- every tagged number nudged (percentages by 1 point, dollars by 10%, gaps by 2 points)
- the same nudges with all source tags removed (shows what tags are worth)
- one word changed inside each quote
- a ranking claim changed ("second-highest" to "highest")
Also confirms the clean memo produces no false alarms.

    uv run python scripts/planted_errors.py <run_id> examples/crm/memo.md
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from dayone.store import load_evidence, load_run
from dayone.verify import NUMBER, QUOTE, TAG, check_draft


def nudge(match: re.Match[str]) -> str:
    text = match.group(0)
    if match.group("usd"):
        raw = match.group("usdv").replace(",", "")
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        return text.replace(match.group("usdv"), f"{float(raw) * 1.1:.{decimals}f}", 1)
    group = "pctv" if match.group("pct") else "ptsv"
    raw = match.group(group)
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    step = 1.0 if match.group("pct") else 2.0
    return text.replace(raw, f"{float(raw) + step:.{decimals}f}", 1)


def outside_quotes(text: str) -> list[re.Match[str]]:
    spans = [m.span() for m in QUOTE.finditer(text)]
    return [m for m in NUMBER.finditer(text) if not any(a <= m.start() < b for a, b in spans)]


def mutate_numbers(text: str) -> list[str]:
    return [text[: m.start()] + nudge(m) + text[m.end() :] for m in outside_quotes(text)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("memo")
    parser.add_argument("--out")
    args = parser.parse_args()
    result = load_run(args.run_id)
    _, corpus = load_evidence(args.run_id)
    memo = Path(args.memo).read_text(encoding="utf-8")

    def caught(draft: str) -> bool:
        return not check_draft(result, draft, corpus)["passed"]

    clean = check_draft(result, memo, corpus)
    tagged = mutate_numbers(memo)
    untagged_memo = TAG.sub("", memo)
    untagged = mutate_numbers(untagged_memo)
    quotes = []
    for m in QUOTE.finditer(memo):
        words = m.group(1).split()
        if len(words) >= 6:
            words[len(words) // 2] = "substantially"
            quotes.append(memo.replace(m.group(1), " ".join(words), 1))
    rankings = [memo.replace("second-highest", "highest", 1)] if "second-highest" in memo else []

    summary = {
        "clean_memo_passes": clean["passed"],
        "clean_memo_checked": clean["checked"],
        "tagged_numbers": {"planted": len(tagged), "caught": sum(map(caught, tagged))},
        "untagged_numbers": {"planted": len(untagged), "caught": sum(map(caught, untagged))},
        "quotes": {"planted": len(quotes), "caught": sum(map(caught, quotes))},
        "rankings": {"planted": len(rankings), "caught": sum(map(caught, rankings))},
    }
    print(json.dumps(summary, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
