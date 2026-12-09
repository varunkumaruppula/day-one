"""Fair baseline builder: the starting point for a pay-for-results deal.

A fee paid on "savings" needs a baseline: what costs would have been without the program.
The naive baseline freezes the base year's cost share. But costs move with the market:
if peers' costs fell 2 points as a share of revenue, part of the client's fall would have
happened anyway, and the naive baseline pays for it. The fair baseline moves the base-year
share by the peers' median change.

    adjusted baseline (year t) = target's base-year share + peers' median change since base
    fair saving (year t)       = (adjusted baseline - target's share in year t) x revenue

It works on core cost (sales and marketing + R&D + G&A) as a share of revenue, so revenue
growth is already taken out. Restructuring charges are not in core cost.
"""

from __future__ import annotations

import statistics
from datetime import date
from typing import Any

from .engine import CompanyData
from .method import parse_tables
from .proof import closest, series

DEFAULT_RULES = {
    "align_days": 200.0,  # a peer year counts if it ends this close to the target's
    "min_peers": 3.0,  # fewer peers in a year: no adjustment that year
    "max_drift_pts": 5.0,  # the adjustment is capped at this many points either way
    "revenue_swing_pct": 0.25,  # a bigger revenue change in a year is flagged
}


def rules_from(text: str | None) -> dict[str, float]:
    rules = dict(DEFAULT_RULES)
    for table in parse_tables(text or ""):
        for row in table:
            key, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if key in rules and value:
                rules[key] = float(value.rstrip("%")) / 100 if value.endswith("%") else float(value)
    return rules


def fair_baseline(
    target: CompanyData,
    peers: dict[str, CompanyData],
    base_when: date,
    rules: dict[str, float],
    deals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Naive and fair savings for each year after the base year."""
    mine = series(target)
    base = closest(mine, base_when, rules["align_days"])
    if base is None:
        raise ValueError("no fiscal year of the target ends near that base date")
    peer_series = {t: series(c) for t, c in peers.items()}
    peer_base = {
        t: b
        for t, rows in peer_series.items()
        if (b := closest(rows, base["end"], rules["align_days"]))
    }
    cap = rules["max_drift_pts"] / 100
    years: list[dict[str, Any]] = []
    previous_revenue = base["revenue"]
    for row in (r for r in mine if r["end"] > base["end"]):
        changes = []
        used = []
        for ticker, rows in peer_series.items():
            if ticker not in peer_base:
                continue
            now = closest(rows, row["end"], rules["align_days"])
            if now is None or now["end"] <= peer_base[ticker]["end"]:
                continue
            changes.append(now["core_pct"] - peer_base[ticker]["core_pct"])
            used.append(ticker)
        flags = []
        if len(changes) >= rules["min_peers"]:
            drift = statistics.median(changes)
            capped = max(-cap, min(cap, drift))
            if capped != drift:
                flags.append(f"peer change capped at {rules['max_drift_pts']:.0f} points")
        else:
            drift = capped = 0.0
            flags.append(f"fewer than {rules['min_peers']:.0f} peers: no adjustment this year")
        swing = row["revenue"] / previous_revenue - 1 if previous_revenue else 0.0
        if abs(swing) > rules["revenue_swing_pct"]:
            flags.append(f"revenue moved {swing:+.0%} in a year: check for a deal or a split")
        for deal in deals or []:
            closed = date.fromisoformat(deal["filed"])
            if base["end"] < closed <= row["end"]:
                flags.append(f"a deal closed on {deal['filed']} (8-K Item 2.01): adjust the base")
        adjusted = base["core_pct"] + capped
        years.append(
            {
                "end": row["end"].isoformat(),
                "revenue_usd": row["revenue"],
                "target_core_pct": row["core_pct"],
                "peer_change_pts": drift * 100,
                "peer_change_used_pts": capped * 100,
                "baseline_pct": base["core_pct"],
                "adjusted_baseline_pct": adjusted,
                "naive_saving_usd": (base["core_pct"] - row["core_pct"]) * row["revenue"],
                "fair_saving_usd": (adjusted - row["core_pct"]) * row["revenue"],
                "difference_usd": -capped * row["revenue"],
                "peers_used": used,
                "flags": flags,
            }
        )
        previous_revenue = row["revenue"]
    naive = sum(y["naive_saving_usd"] for y in years)
    fair = sum(y["fair_saving_usd"] for y in years)
    return {
        "target": target.ticker,
        "name": target.name,
        "base_end": base["end"].isoformat(),
        "base_core_pct": base["core_pct"],
        "peers": sorted(peers),
        "years": years,
        "totals": {
            "naive_saving_usd": naive,
            "fair_saving_usd": fair,
            "difference_usd": naive - fair,
        },
        "rules": rules,
        "note": "Core cost = sales and marketing + R&D + G&A as a share of revenue. The fair "
        "baseline moves the base-year share by the peers' median change, so the market's "
        "own movement is not paid for as a saving. A starting point for the contract terms, "
        "which a pricing team and the client agree.",
    }
