"""Client data intake checker: before any analysis, check that a client's data extract
maps to the cost taxonomy and adds up to the reported P&L.

Checks, in order of how much they block the work:

1. Ties: each line's mapped total against the reported number, and operating income.
2. Unmapped accounts: none of the rules in method/intake.md fit them.
3. Duplicates: the same account twice.
4. Credits in expense accounts: a negative cost, often a reversal or a misposting.

The amounts are taken as positive for revenue and costs, the way a management P&L shows
them. It reads a file the case team gives it and writes nothing back to the client.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any

from .annual import word_pattern
from .method import parse_tables

LINES = ("revenue", "cost_of_revenue", "sm", "rd", "ga", "other_opex")
DEFAULT_PARAMS = {"tie_tolerance": 0.005, "unmapped_limit": 0.01}


def rules_from(text: str | None) -> tuple[list[tuple[str, Any]], dict[str, float]]:
    rules: list[tuple[str, Any]] = []
    params = dict(DEFAULT_PARAMS)
    for table in parse_tables(text or ""):
        for row in table:
            key, words = row.get("Key", "").strip(), row.get("Account name words", "")
            pattern = word_pattern(words) if key and words else None
            if pattern is not None:
                rules.append((key, pattern))
            name, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if name in params and value:
                params[name] = (
                    float(value.rstrip("%")) / 100 if value.endswith("%") else float(value)
                )
    return rules, params


def read_rows(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or any(c not in rows[0] for c in columns):
        raise ValueError(f"{path.name} needs columns {columns}")
    return rows


def check_intake(
    trial_balance: list[dict[str, str]],
    reported: dict[str, float],
    method_text: str | None,
    made_up: bool = False,
) -> dict[str, Any]:
    rules, params = rules_from(method_text)
    if not rules:
        raise ValueError("method/intake.md has no mapping rules")
    mapped: list[dict[str, Any]] = []
    seen = Counter((r["account_id"], r["account_name"]) for r in trial_balance)
    for row in trial_balance:
        amount = float(row["amount_usd"])
        key = next((k for k, pattern in rules if pattern.search(row["account_name"])), None)
        word = ""
        if key:
            pattern = dict(rules)[key]
            match = pattern.search(row["account_name"])
            word = match.group(0) if match else ""
        mapped.append(
            {
                "account_id": row["account_id"],
                "account_name": row["account_name"],
                "amount_usd": amount,
                "key": key or "unmapped",
                "matched_word": word,
            }
        )
    totals = {line: sum(m["amount_usd"] for m in mapped if m["key"] == line) for line in LINES}
    cost_lines = [line for line in LINES if line != "revenue"]
    total_cost = sum(totals[line] for line in cost_lines)
    ties = {}
    for line, value in reported.items():
        if line == "operating_income":
            ours = totals["revenue"] - total_cost
        elif line in totals:
            ours = totals[line]
        else:
            continue
        gap = ours - value
        ties[line] = {
            "reported_usd": value,
            "mapped_usd": ours,
            "gap_usd": gap,
            "gap_pct": gap / value if value else 0.0,
            "ties": abs(gap) <= abs(value) * params["tie_tolerance"],
        }
    unmapped = [m for m in mapped if m["key"] == "unmapped"]
    unmapped_usd = sum(abs(m["amount_usd"]) for m in unmapped)
    duplicates = [
        {"account_id": a, "account_name": n, "times": c} for (a, n), c in seen.items() if c > 1
    ]
    credits = [m for m in mapped if m["key"] in cost_lines and m["amount_usd"] < 0]
    problems: list[dict[str, Any]] = []
    for line, tie in ties.items():
        if not tie["ties"]:
            problems.append(
                {
                    "severity": "blocker",
                    "check": "tie",
                    "line": line,
                    "detail": f"{line}: mapped {tie['mapped_usd']:,.0f} against reported "
                    f"{tie['reported_usd']:,.0f} (gap {tie['gap_usd']:+,.0f})",
                }
            )
    share = unmapped_usd / total_cost if total_cost else 0.0
    if unmapped:
        problems.append(
            {
                "severity": "blocker" if share > params["unmapped_limit"] else "warning",
                "check": "unmapped",
                "line": "",
                "detail": f"{len(unmapped)} account(s) match no rule: "
                + ", ".join(f"{m['account_id']} {m['account_name']}" for m in unmapped),
            }
        )
    for dup in duplicates:
        problems.append(
            {
                "severity": "blocker",
                "check": "duplicate",
                "line": "",
                "detail": f"account {dup['account_id']} {dup['account_name']} appears "
                f"{dup['times']} times",
            }
        )
    for credit in credits:
        problems.append(
            {
                "severity": "warning",
                "check": "credit",
                "line": credit["key"],
                "detail": f"account {credit['account_id']} {credit['account_name']} is negative "
                f"({credit['amount_usd']:,.0f}) in a cost line",
            }
        )
    # for a line that doesn't tie, point at the accounts that could explain the gap
    for problem in problems:
        if problem["check"] != "tie" or problem["line"] == "operating_income":
            continue
        gap = ties[problem["line"]]["gap_usd"]
        suspects = [
            f"{m['account_id']} {m['account_name']}"
            for m in mapped
            if (
                m["key"] == problem["line"]
                and (m["amount_usd"] < 0 or seen[(m["account_id"], m["account_name"])] > 1)
            )
            or (m["key"] == "unmapped" and abs(abs(m["amount_usd"]) - abs(gap)) <= 0.25 * abs(gap))
        ]
        if suspects:
            problem["suspects"] = sorted(set(suspects))
    blockers = sum(1 for p in problems if p["severity"] == "blocker")
    return {
        "made_up_data": made_up,
        "accounts": len(mapped),
        "mapping": mapped,
        "totals": {f"{k}_usd": v for k, v in totals.items()},
        "ties": ties,
        "unmapped_share_pct": share,
        "problems": problems,
        "ready": blockers == 0,
        "blockers": blockers,
        "params": params,
        "note": "Mapping by account-name rules in method/intake.md. A person confirms the "
        "mapping with the client's finance team before any analysis.",
    }
