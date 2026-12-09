"""Case simulator: practice cases built from real filings, with answers checked.

A case gives the facts a consultant would have on day one (revenue, a cost line, the
peers' shares) and asks five questions whose answers come from the benchmark run. A new
joiner answers; the checker grades each answer and explains the right one.
"""

from __future__ import annotations

import random
import re
import statistics
from typing import Any

NAMES = {
    "cost_of_revenue": ("cost of revenue", "cogs", "cost of sales"),
    "sm": ("sales and marketing", "s&m", "sales & marketing"),
    "ga": ("general and administrative", "g&a", "general & administrative"),
    "sga": ("sg&a", "selling, general and administrative"),
    "rd": ("research and development", "r&d"),
}


def new_case(run: dict[str, Any], seed: int = 7) -> dict[str, Any]:
    """A practice case on one cost line with a gap to the peer median."""
    target = run["target"]
    lines = run["sizing"]["lines"]
    gapped = [k for k, v in lines.items() if v.get("sized") and v.get("gap_pts", 0) > 0]
    if not gapped:
        raise ValueError("no sized cost line is above the peer median in this run")
    rng = random.Random(seed)
    key = rng.choice(sorted(gapped))
    line = lines[key]
    p0 = run["stats"]["p0"][f"{key}_pct"]
    peer_shares = {t: v for t, v in p0["peers"].items()}
    biggest = max(gapped, key=lambda k: lines[k]["gap_pts"])
    name = NAMES.get(key, (key,))[0]
    revenue = run["sizing"]["revenue_usd"]
    company = run["companies"][target]["name"]
    facts = [
        f"{company} ({target}) had revenue of ${revenue / 1e9:.2f} billion in its latest "
        f"fiscal year, and spent ${line['line_cost_usd'] / 1e9:.2f} billion on {name}.",
        f"Its peers spent this share of revenue on {name}: "
        + ", ".join(f"{t} {v:.1%}" for t, v in sorted(peer_shares.items()))
        + ".",
        f"The firm's rule: a conservative saving closes {line['share']:.0%} of the gap to the "
        "peer median, applied to revenue.",
    ]
    questions = [
        {
            "id": "q1",
            "ask": f"What share of revenue does {target} spend on {name}?",
            "kind": "pct",
            "answer": line["target_pct"],
        },
        {
            "id": "q2",
            "ask": f"What is the peers' median share for {name}?",
            "kind": "pct",
            "answer": statistics.median(peer_shares.values()),
        },
        {
            "id": "q3",
            "ask": "How many percentage points above the median is it?",
            "kind": "pts",
            "answer": (line["target_pct"] - statistics.median(peer_shares.values())) * 100,
        },
        {
            "id": "q4",
            "ask": "What is the conservative saving, in dollars a year?",
            "kind": "usd",
            "answer": line["conservative_usd"],
        },
        {
            "id": "q5",
            "ask": "Of the sized cost lines, which has the biggest gap to its median?",
            "kind": "line",
            "answer": biggest,
        },
    ]
    return {
        "target": target,
        "run_id": run["meta"]["run_id"],
        "line": key,
        "facts": facts,
        "questions": questions,
        "note": "Built from SEC filings through a Day-One run. Answers are checked against the "
        "run: shares within 0.2 points, dollars within 5%.",
    }


def _number(text: str) -> float | None:
    """A number as a person writes it: '34.5%', '6.6', '$1.4 billion', '1,378m'."""
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", text.replace("$", ""))
    if not match:
        return None
    value = float(match.group(0).replace(",", ""))
    after = text.replace("$", "")[match.end() :].strip().lower()
    word = re.match(r"[a-z]+", after)
    scale = {
        "b": 1e9,
        "bn": 1e9,
        "billion": 1e9,
        "m": 1e6,
        "mm": 1e6,
        "million": 1e6,
        "k": 1e3,
        "thousand": 1e3,
    }
    return value * scale.get(word.group(0), 1.0) if word else value


def check_answers(case: dict[str, Any], answers: list[str]) -> dict[str, Any]:
    graded = []
    for question, given in zip(case["questions"], answers, strict=False):
        right = question["answer"]
        if question["kind"] == "line":
            names = (right, *NAMES.get(right, ()))
            ok = given.strip().lower() in names
            shown = NAMES.get(right, (right,))[0]
        else:
            value = _number(given)
            if question["kind"] == "pct" and value is not None:
                value = value / 100 if value > 1 or "%" in given else value
            if question["kind"] == "pct":
                ok = value is not None and abs(value - right) <= 0.002
                shown = f"{right:.1%}"
            elif question["kind"] == "pts":
                ok = value is not None and abs(value - right) <= 0.2
                shown = f"{right:.1f} points"
            else:
                ok = value is not None and abs(value - right) <= 0.05 * abs(right)
                shown = (
                    f"${right / 1e9:.2f} billion"
                    if right >= 1e9
                    else f"${right / 1e6:,.0f} million"
                )
        graded.append({"id": question["id"], "given": given, "correct": ok, "answer": shown})
    score = sum(1 for g in graded if g["correct"])
    return {"score": score, "of": len(case["questions"]), "graded": graded}
