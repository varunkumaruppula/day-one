"""Restructuring atlas: every announced cost program in several sectors, and what
happened to core cost next, against each company's own sector peers.

It runs Promise vs. Proof on each peer set and adds the results up: how many programs
kept costs down, faded or showed no clear edge, by sector and by year announced.
"""

from __future__ import annotations

import statistics
from typing import Any

TWO_YEARS = ("kept costs down", "faded", "late gain", "no clear edge")
ONE_YEAR = ("early gain", "no clear edge yet")


def summarize(programs: list[dict[str, Any]]) -> dict[str, Any]:
    """Rates use only programs with the same amount of evidence: two full years after
    (kept down, faded, late gain, no clear edge), or one year so far (early gain or not)."""
    counts: dict[str, int] = {}
    for p in programs:
        counts[p["verdict"]] = counts.get(p["verdict"], 0) + 1
    two = sum(counts.get(v, 0) for v in TWO_YEARS)
    one = sum(counts.get(v, 0) for v in ONE_YEAR)
    out: dict[str, Any] = {
        "programs": len(programs),
        "judged": two + one,
        "two_years": two,
        "one_year": one,
        "counts": counts,
        "kept_costs_down": counts.get("kept costs down", 0),
    }
    if two:
        out["kept_costs_down_pct"] = counts.get("kept costs down", 0) / two
        out["held_pct"] = (counts.get("kept costs down", 0) + counts.get("late gain", 0)) / two
    if one:
        out["early_gain_pct"] = counts.get("early gain", 0) / one
    nxt = [p["next"]["vs_peers_pts"] for p in programs if p.get("next")]
    latest = [
        p["latest"]["vs_peers_pts"]
        for p in programs
        if p.get("latest") and p.get("next") and p["latest"]["end"] != p["next"]["end"]
    ]
    if nxt:
        out["median_next_vs_peers_pts"] = statistics.median(nxt)
    if latest:
        out["median_latest_vs_peers_pts"] = statistics.median(latest)
    return out


def atlas(reports: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """reports: {peer set: Promise vs. Proof report}."""
    sectors = {name: summarize(r["programs"]) for name, r in reports.items()}
    every = [dict(p, sector=name) for name, r in reports.items() for p in r["programs"]]
    by_year: dict[str, list[dict[str, Any]]] = {}
    for p in every:
        by_year.setdefault(p["filed"][:4], []).append(p)
    return {
        "sectors": sectors,
        "overall": summarize(every),
        "by_year": {year: summarize(ps) for year, ps in sorted(by_year.items())},
        "repeat_companies": {name: r["summary"]["repeat_companies"] for name, r in reports.items()},
        "programs": every,
        "untrusted_text": True,
        "note": "Each program is measured against its own sector's peers: core cost (sales and "
        "marketing + R&D + G&A, or SG&A where a company reports no R&D) as a share of revenue, "
        "the company's change minus the peers' median change. 'Held' counts programs that kept "
        "costs down or gained late, out of programs with two full years after them; 'early "
        "gain' is out of programs with one year so far. It shows what happened, not why.",
    }
