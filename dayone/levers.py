"""AI savings map: where AI agents could lower a company's costs, by function.

    saving range = cost pool x addressable share (range) x AI impact (range)

The cost pool comes from the company's own filing, through a benchmark run. The two
ranges are expert judgments from an assumptions table (method/levers.md, which ships
empty). A row without both ranges and a source is skipped, never guessed.
"""

from __future__ import annotations

import re
from typing import Any

from .method import parse_tables

RANGE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*%\s*$")


def _range(text: str) -> tuple[float, float] | None:
    match = RANGE.match(text or "")
    if not match:
        return None
    low, high = float(match.group(1)) / 100, float(match.group(2)) / 100
    return (low, high) if 0 <= low <= high <= 1 else None


def assumptions_from(text: str) -> tuple[list[dict[str, Any]], str]:
    """Rows of the assumptions table, and the file's first line (its label)."""
    label = next((line.strip() for line in text.splitlines() if line.strip()), "")
    rows = []
    for table in parse_tables(text):
        for row in table:
            if not row.get("Function"):
                continue
            rows.append(
                {
                    "function": row["Function"].strip(),
                    "line": row.get("Cost line", "").strip(),
                    "addressable": _range(row.get("Addressable share", "")),
                    "impact": _range(row.get("AI impact", "")),
                    "source": row.get("Source", "").strip(),
                }
            )
    return rows, label


def savings_map(run: dict[str, Any], assumptions_text: str, made_up: bool) -> dict[str, Any]:
    target = run["target"]
    values = run["companies"][target]["periods"][0]["values"]
    rows, label = assumptions_from(assumptions_text)
    out, skipped, notes = [], [], []
    share_by_line: dict[str, float] = {}
    for row in rows:
        line = row["line"]
        pool_key = (
            line
            if line in values
            else ("sga" if line in ("sm", "ga") and "sga" in values else None)
        )
        if not (row["addressable"] and row["impact"] and row["source"]):
            skipped.append({"function": row["function"], "reason": "no ranges or source yet"})
            continue
        if pool_key is None:
            skipped.append(
                {"function": row["function"], "reason": f"the filing has no {line} line"}
            )
            continue
        pool = values[pool_key]
        (a_low, a_high), (i_low, i_high) = row["addressable"], row["impact"]
        share_by_line[pool_key] = share_by_line.get(pool_key, 0.0) + a_high
        out.append(
            {
                "function": row["function"],
                "line": pool_key,
                "pool_usd": pool,
                "addressable_low_pct": a_low,
                "addressable_high_pct": a_high,
                "impact_low_pct": i_low,
                "impact_high_pct": i_high,
                "saving_low_usd": pool * a_low * i_low,
                "saving_high_usd": pool * a_high * i_high,
                "source": row["source"],
            }
        )
    for line, share in share_by_line.items():
        if share > 1:
            notes.append(f"Addressable shares on {line} add up to more than 100% at the high end.")
    if any(r["line"] == "sga" for r in out):
        notes.append("This company reports SG&A only, so sales and G&A functions share one pool.")
    revenue = values.get("revenue") or 0.0
    low = sum(r["saving_low_usd"] for r in out)
    high = sum(r["saving_high_usd"] for r in out)
    return {
        "target": target,
        "fiscal_year_end": run["companies"][target]["periods"][0]["end"],
        "run_id": run["meta"]["run_id"],
        "made_up_assumptions": made_up,
        "assumptions_label": label,
        "functions": out,
        "skipped": skipped,
        "totals": {
            "saving_low_usd": low,
            "saving_high_usd": high,
            "saving_low_pct": low / revenue if revenue else 0.0,
            "saving_high_pct": high / revenue if revenue else 0.0,
        },
        "notes": notes,
        "note": "Saving = cost pool x addressable share x AI impact. Pools are the company's "
        "reported costs; the two shares are the assumptions table's, with its sources. A range "
        "to test with the client, not a forecast.",
    }
