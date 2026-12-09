"""Promise vs. Proof: did a company's announced cost programs show up in its numbers,
and did they last, compared with its peers?

A program is an 8-K with Item 2.05 (found by the cost-action radar), or a fiscal year with
large restructuring charges and no such 8-K nearby. Core cost = sales and marketing + R&D
+ G&A, as a share of revenue; restructuring charges sit in their own line and are left out.
Change against peers = the company's change minus the peers' median change over the same
fiscal years. The thresholds live in method/proof.md, owned by experts.

It shows what happened, not why: fast sales growth or a merger also moves these ratios.
"""

from __future__ import annotations

import re
import statistics
from datetime import date, timedelta
from typing import Any

from .engine import CompanyData
from .method import _percent, parse_tables

DEFAULT_RULES = {
    "clear_edge_pts": 1.0,
    "align_days": 200.0,
    "charge_signal_pct": 0.005,
    "repeat_months": 24.0,
}
_RESHUFFLE = re.compile(
    r"\b(hire|hiring|reinvest\w*|redeploy\w*|re-?allocat\w*|redirect\w*)\b", re.I
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
VERDICTS = (
    "kept costs down",
    "early gain",
    "late gain",
    "faded",
    "no clear edge",
    "no clear edge yet",
    "too early",
    "no data",
)


def rules_from(text: str | None) -> dict[str, float]:
    """The thresholds from method/proof.md (Parameter | Value table), else the defaults."""
    rules = dict(DEFAULT_RULES)
    for table in parse_tables(text or ""):
        for row in table:
            key, value = row.get("Parameter", ""), row.get("Value", "")
            if key in rules and value:
                rules[key] = _percent(value)
    return rules


def core_pct(values: dict[str, float], reports_rd: bool = True) -> float | None:
    """Sales and marketing + R&D + G&A (or SG&A + R&D) as a share of revenue. A company
    that never reports R&D (most retailers) has none, so its core cost is SG&A alone."""
    revenue = values.get("revenue")
    if not revenue:
        return None
    rd = values.get("rd", None if reports_rd else 0.0)
    if rd is None:
        return None
    if "sm" in values and "ga" in values:
        cost = values["sm"] + rd + values["ga"]
    elif "sga" in values:
        cost = values["sga"] + rd
    else:
        return None
    return cost / revenue


def series(company: CompanyData) -> list[dict[str, Any]]:
    """A company's fiscal years, oldest first, with core cost and restructuring charges."""
    rows = []
    reports_rd = any("rd" in period.values for period in company.periods)
    for period in company.periods:
        pct = core_pct(period.values, reports_rd)
        if pct is None:
            continue
        rows.append(
            {
                "end": period.end,
                "core_pct": pct,
                "revenue": period.values["revenue"],
                "restructuring": abs(period.values.get("restructuring", 0.0)),
                "op_margin_pct": (
                    period.values["operating_income"] / period.values["revenue"]
                    if "operating_income" in period.values
                    else None
                ),
            }
        )
    return sorted(rows, key=lambda r: r["end"])


def closest(rows: list[dict[str, Any]], when: date, limit: float) -> dict[str, Any] | None:
    """The fiscal year whose end is nearest `when`, if within `limit` days."""
    if not rows:
        return None
    best = min(rows, key=lambda r: abs((r["end"] - when).days))
    return best if abs((best["end"] - when).days) <= limit else None


def charge_programs(
    ticker: str, rows: list[dict[str, Any]], announced: list[date], rules: dict[str, float]
) -> list[dict[str, Any]]:
    """Fiscal years with restructuring charges above the threshold and no 8-K program from
    200 days before to 400 days after (charges usually land the year after an 8-K)."""
    found = []
    for row in rows:
        share = row["restructuring"] / row["revenue"] if row["revenue"] else 0.0
        if share < rules["charge_signal_pct"]:
            continue
        near = any(-200 <= (row["end"] - when).days <= 400 for when in announced)
        if not near:
            found.append(
                {
                    "ticker": ticker,
                    "source": "restructuring charges in the 10-K",
                    "filed": row["end"].isoformat(),
                    "charges_pct": share,
                    "quotes": [],
                    "headline": {},
                    "url": "",
                }
            )
    return found


def _reshuffle_quote(section: str) -> str:
    for sentence in _SENTENCE.split(" ".join(section.split())):
        if _RESHUFFLE.search(sentence) and 6 <= len(sentence.split()) <= 70:
            return sentence
    return ""


def verdict(measured: dict[str, Any], rules: dict[str, float]) -> str:
    """Plain words for what the numbers did against peers."""
    nxt, last = measured.get("next"), measured.get("latest")
    if not nxt:
        return "too early"
    edge = rules["clear_edge_pts"]
    better_next = nxt["vs_peers_pts"] <= -edge
    if not last or last["end"] == nxt["end"]:
        return "early gain" if better_next else "no clear edge yet"
    better_last = last["vs_peers_pts"] <= -edge
    if better_next and better_last:
        return "kept costs down"
    if better_next:
        return "faded"
    if better_last:
        return "late gain"
    return "no clear edge"


def measure(
    program: dict[str, Any], all_series: dict[str, list[dict[str, Any]]], rules: dict[str, float]
) -> dict[str, Any]:
    """Core cost before and after one program, against the peers' median change."""
    ticker = program["ticker"]
    rows = all_series.get(ticker, [])
    base = closest(rows, date.fromisoformat(program["filed"]), rules["align_days"])
    out = {k: v for k, v in program.items() if k != "section"}
    out["base_end"] = base["end"].isoformat() if base else None
    out["base_core_pct"] = base["core_pct"] if base else None
    reshuffle = _reshuffle_quote(program.get("section", ""))
    if reshuffle:
        out["reshuffle_quote"] = reshuffle
    later = [r for r in rows if base and r["end"] > base["end"]]
    if not base:
        filed = date.fromisoformat(program["filed"])
        # announced after the last fiscal year closed: no full year to judge yet
        out["verdict"] = "too early" if rows and filed > rows[-1]["end"] else "no data"
        return out
    for label, row in (
        ("next", later[0] if later else None),
        ("latest", later[-1] if later else None),
    ):
        if row is None:
            continue
        deltas = []
        for peer, peer_rows in all_series.items():
            if peer == ticker:
                continue
            b = closest(peer_rows, base["end"], rules["align_days"])
            e = closest(peer_rows, row["end"], rules["align_days"])
            if b and e and e["end"] > b["end"]:
                deltas.append((e["core_pct"] - b["core_pct"]) * 100)
        if not deltas:
            continue
        change = (row["core_pct"] - base["core_pct"]) * 100
        peer_change = statistics.median(deltas)
        out[label] = {
            "end": row["end"].isoformat(),
            "core_pct": row["core_pct"],
            "change_pts": change,
            "peer_change_pts": peer_change,
            "vs_peers_pts": change - peer_change,
            "peers_used": len(deltas),
        }
    out["verdict"] = verdict(out, rules)
    return out


def repeat_companies(programs: list[dict[str, Any]], months: float) -> list[str]:
    """Companies with two 8-K programs within `months` of each other."""
    by_company: dict[str, list[date]] = {}
    for program in programs:
        if program.get("source", "8-K") == "8-K":
            by_company.setdefault(program["ticker"], []).append(
                date.fromisoformat(program["filed"])
            )
    window = timedelta(days=round(months * 30.44))
    repeats = []
    for ticker, dates in by_company.items():
        dates.sort()
        if any(b - a <= window for a, b in zip(dates, dates[1:], strict=False)):
            repeats.append(ticker)
    return sorted(repeats)


def promise_vs_proof(
    companies: dict[str, CompanyData],
    actions: list[dict[str, Any]],
    sections: dict[str, str],
    rules: dict[str, float],
    since: date | None = None,
) -> dict[str, Any]:
    """Measure every program for these companies. `actions` come from cost_actions;
    `sections` maps "8k-<accession>" to the verbatim Item 2.05 text. Years with large
    restructuring charges count only from `since`, like the 8-Ks."""
    all_series = {t: series(c) for t, c in companies.items()}
    programs: list[dict[str, Any]] = []
    for action in actions:
        programs.append(
            {
                "ticker": action["ticker"],
                "source": "8-K",
                "filed": action["filed"],
                "accn": action["accn"],
                "headline": action.get("headline", {}),
                "quotes": action.get("quotes", []),
                "url": action.get("url", ""),
                "section": sections.get(f"8k-{action['accn']}", ""),
            }
        )
    for ticker, rows in all_series.items():
        announced = [date.fromisoformat(p["filed"]) for p in programs if p["ticker"] == ticker]
        programs.extend(
            p
            for p in charge_programs(ticker, rows, announced, rules)
            if since is None or p["filed"] >= since.isoformat()
        )
    return measure_programs(companies, programs, rules)


def measure_programs(
    companies: dict[str, CompanyData],
    programs: list[dict[str, Any]],
    rules: dict[str, float],
    note: str | None = None,
) -> dict[str, Any]:
    """Measure any list of promises (cost programs, AI statements, deals) the same way:
    core cost against the peers' median change, the year after and in the latest year."""
    all_series = {t: series(c) for t, c in companies.items()}
    measured = sorted(
        (measure(p, all_series, rules) for p in programs),
        key=lambda m: (m["filed"], m["ticker"]),
        reverse=True,
    )
    counts = {v: sum(1 for m in measured if m["verdict"] == v) for v in VERDICTS}
    judged = [m for m in measured if m["verdict"] not in ("too early", "no data")]
    return {
        "companies": sorted(companies),
        "programs": measured,
        "summary": {
            "programs": len(measured),
            "judged": len(judged),
            "counts": {k: v for k, v in counts.items() if v},
            "repeat_companies": repeat_companies(measured, rules["repeat_months"]),
        },
        "rules": rules,
        "untrusted_text": True,
        "note": note
        or "Core cost = sales and marketing + R&D + G&A as a share of revenue. "
        "Change against peers = the company's change minus the peers' median change. "
        "It shows what happened, not why. Quotes are verbatim filing text.",
    }
