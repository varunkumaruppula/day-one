"""Value at stake, from the outside: what closing the gap to peers could be worth.

Three views, never added together:

- Cost: the run's sizing (gap to the peer median, times revenue, times the addressable
  share in method/sizing.md). A yearly saving.
- Working capital: days of receivables, inventory and payables against the peers'
  median. Closing part of a gap releases cash once; it is not a yearly saving.
- Margin: what the operating margin gap to the peer median is worth a year. It overlaps
  with the cost view, so it is context, not a third prize.

Balances are seasonal (annual billing in the last quarter, holiday inventory), so days
use the average of the four quarter-end balances when the 10-Qs report them.
"""

from __future__ import annotations

import statistics
from datetime import date
from typing import Any

from .facts import ANNUAL_FORMS, Fact
from .method import parse_tables

DEFAULT_TAGS = {
    "receivables": ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent"],
    "inventory": ["InventoryNet", "InventoryFinishedGoods"],
    "payables": ["AccountsPayableCurrent", "AccountsPayableTradeCurrent"],
}
DEFAULT_SHARES = {"dso": (0.5, 1.0), "dio": (0.5, 1.0), "dpo": (0.25, 0.5)}
DEFAULT_PARAMS = {
    "min_peers": 3.0,
    "dpo_min_cogs_share": 0.4,  # below this, payables mostly pay for operating costs
    "year_end_gap_days": 45.0,  # peers whose year ends further away are flagged
}
MATCH_DAYS = 10  # a balance sheet date within this many days of a period end
QUARTER_FORMS = frozenset({"10-Q", "10-Q/A"}) | ANNUAL_FORMS
LEVERS = (  # metric, balance, base for one day, worse when the target is higher?
    ("dso", "receivables", "revenue_usd", True),
    ("dio", "inventory", "cost_of_revenue_usd", True),
    ("dpo", "payables", "cost_of_revenue_usd", False),
)


def rules_from(
    text: str | None,
) -> tuple[dict[str, list[str]], dict[str, tuple[float, float]], dict[str, float]]:
    """Tags, shares and parameters from method/stake.md, else the defaults."""
    tags = {k: list(v) for k, v in DEFAULT_TAGS.items()}
    shares = dict(DEFAULT_SHARES)
    params = dict(DEFAULT_PARAMS)
    for table in parse_tables(text or ""):
        for row in table:
            key = row.get("Key", "").strip()
            if key in tags and row.get("XBRL tags"):
                tags[key] = [t.strip() for t in row["XBRL tags"].split(",") if t.strip()]
            if key in shares and row.get("Conservative share") and row.get("Stretch share"):
                shares[key] = (_number(row["Conservative share"]), _number(row["Stretch share"]))
            name, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if name in params and value:
                params[name] = _number(value)
    return tags, shares, params


def _number(text: str) -> float:
    text = text.strip()
    return float(text.rstrip("%")) / 100 if text.endswith("%") else float(text)


def instant_facts(
    companyfacts: dict[str, Any], tag: str, forms: frozenset[str] = ANNUAL_FORMS
) -> dict[date, Fact]:
    """Balance sheet values of one tag, keyed by date (latest filing wins, so
    restatements replace the original)."""
    entries = (
        companyfacts.get("facts", {})
        .get("us-gaap", {})
        .get(tag, {})
        .get("units", {})
        .get("USD", [])
    )
    best: dict[date, Fact] = {}
    for entry in entries:
        if entry.get("form") not in forms or "start" in entry:
            continue
        end = date.fromisoformat(entry["end"])
        filed = date.fromisoformat(entry["filed"])
        fact = Fact(tag, float(entry["val"]), end, end, entry["accn"], entry["form"], filed)
        current = best.get(end)
        if current is None or (fact.filed, fact.accn) > (current.filed, current.accn):
            best[end] = fact
    return best


def balance_at(companyfacts: dict[str, Any], tags: list[str], when: date) -> Fact | None:
    """The first tag (in preference order) with a value at the fiscal year end."""
    for tag in tags:
        near = [
            f
            for d, f in instant_facts(companyfacts, tag).items()
            if abs((d - when).days) <= MATCH_DAYS
        ]
        if near:
            return min(near, key=lambda f: abs((f.end - when).days))
    return None


def average_balance(companyfacts: dict[str, Any], tags: list[str], year_end: date) -> float | None:
    """The average of the four quarter-end balances in the fiscal year (three 10-Qs and the
    10-K), or None when the filings don't report four."""
    for tag in tags:
        facts = instant_facts(companyfacts, tag, QUARTER_FORMS)
        inside = sorted(
            (d, f.value) for d, f in facts.items() if -MATCH_DAYS <= (year_end - d).days < 350
        )
        if len(inside) >= 4:
            return sum(value for _, value in inside[-4:]) / 4
    return None


def days_view(
    run: dict[str, Any], facts_by_ticker: dict[str, dict[str, Any]], tags: dict[str, list[str]]
) -> dict[str, dict[str, Any]]:
    """Each company's days of receivables, inventory and payables in its latest year."""
    out: dict[str, dict[str, Any]] = {}
    for ticker, company in run["companies"].items():
        latest = company["periods"][0]
        end = date.fromisoformat(latest["end"])
        revenue = latest["values"].get("revenue")
        cogs = latest["values"].get("cost_of_revenue")
        row: dict[str, Any] = {
            "fiscal_year_end": latest["end"],
            "revenue_usd": revenue,
            "cost_of_revenue_usd": cogs,
        }
        facts = facts_by_ticker.get(ticker, {})
        for metric, key, base_key, _ in LEVERS:
            base = row[base_key]
            fact = balance_at(facts, tags[key], end)
            if fact is None or not base:
                continue
            row[f"{key}_usd"] = fact.value
            row[f"{key}_source"] = {"tag": fact.tag, "accn": fact.accn, "end": fact.end.isoformat()}
            row[f"{metric}_year_end_days"] = fact.value / base * 365
            average = average_balance(facts, [fact.tag], end)
            if average is not None:
                row[f"{key}_avg_usd"] = average
                row[f"{metric}_days"] = average / base * 365
                row[f"{metric}_basis"] = "average of four quarter ends"
            else:
                row[f"{metric}_days"] = row[f"{metric}_year_end_days"]
                row[f"{metric}_basis"] = "year end only"
        if "dso_days" in row and "dpo_days" in row:
            row["ccc_days"] = row["dso_days"] + row.get("dio_days", 0.0) - row["dpo_days"]
        op = latest["values"].get("operating_income")
        if revenue and op is not None:
            row["op_margin_pct"] = op / revenue
        out[ticker] = row
    return out


def _calendar_gap(a: date, b: date) -> float:
    """Days between two year ends on the calendar, ignoring the year: Dec 31 and Jan 31
    are 31 days apart."""
    day_a = (a.month - 1) * 30.44 + a.day
    day_b = (b.month - 1) * 30.44 + b.day
    gap = abs(day_a - day_b)
    return min(gap, 365.25 - gap)


def value_at_stake(
    run: dict[str, Any],
    facts_by_ticker: dict[str, dict[str, Any]],
    method_text: str | None = None,
) -> dict[str, Any]:
    tags, shares, params = rules_from(method_text)
    min_peers = int(params["min_peers"])
    target = run["target"]
    view = days_view(run, facts_by_ticker, tags)
    me = view[target]
    peers = {t: v for t, v in view.items() if t != target}
    my_end = date.fromisoformat(me["fiscal_year_end"])
    far = sorted(
        t
        for t, v in peers.items()
        if _calendar_gap(date.fromisoformat(v["fiscal_year_end"]), my_end)
        > params["year_end_gap_days"]
    )
    cogs_share = (me.get("cost_of_revenue_usd") or 0.0) / (me.get("revenue_usd") or 1.0)

    levers: dict[str, Any] = {}
    for metric, _, base_key, higher_is_worse in LEVERS:
        values = [v[f"{metric}_days"] for v in peers.values() if f"{metric}_days" in v]
        entry: dict[str, Any] = {"peers_with_data": len(values)}
        levers[metric] = entry
        if metric == "dpo" and cogs_share < params["dpo_min_cogs_share"]:
            entry["note"] = (
                f"cost of revenue is {cogs_share:.0%} of revenue, so payables mostly pay for "
                "operating costs and days on cost of revenue aren't meaningful"
            )
            continue
        if f"{metric}_days" not in me:
            entry["note"] = "no value for the target"
            continue
        if len(values) < min_peers:
            entry["note"] = f"fewer than {min_peers} peers report it"
            continue
        median = statistics.median(values)
        mine = me[f"{metric}_days"]
        gap = (mine - median) if higher_is_worse else (median - mine)
        conservative, stretch = shares[metric]
        per_day = me[base_key] / 365
        entry.update(
            {
                "basis": me[f"{metric}_basis"],
                "target_days": mine,
                "target_year_end_days": me[f"{metric}_year_end_days"],
                "median_days": median,
                "gap_days": gap,
                "conservative_share_pct": conservative,
                "stretch_share_pct": stretch,
                "cash_release_conservative_usd": max(gap, 0.0) * per_day * conservative,
                "cash_release_stretch_usd": max(gap, 0.0) * per_day * stretch,
            }
        )
        if gap <= 0:
            entry["note"] = "at or better than the peer median, so no cash to release"

    sized = {k: v for k, v in run.get("sizing", {}).get("lines", {}).items() if v.get("sized")}
    cost = {
        "conservative_usd": sum(v.get("conservative_usd", 0.0) for v in sized.values()),
        "stretch_usd": sum(v.get("stretch_usd", 0.0) for v in sized.values()),
        "lines": {
            k: {
                "conservative_usd": v.get("conservative_usd", 0.0),
                "stretch_usd": v.get("stretch_usd", 0.0),
            }
            for k, v in sized.items()
        },
    }
    margin: dict[str, Any] = {}
    peer_margins = [v["op_margin_pct"] for v in peers.values() if "op_margin_pct" in v]
    if "op_margin_pct" in me and len(peer_margins) >= min_peers and me.get("revenue_usd"):
        median_margin = statistics.median(peer_margins)
        margin = {
            "target_pct": me["op_margin_pct"],
            "median_pct": median_margin,
            "gap_pts": (median_margin - me["op_margin_pct"]) * 100,
            "profit_at_median_usd": max(median_margin - me["op_margin_pct"], 0.0)
            * me["revenue_usd"],
            "note": "overlaps with the cost view; context, never added to it",
        }
    notes = []
    if far:
        notes.append(
            f"Fiscal years end at a different time of year for {', '.join(far)}. Balances "
            "swing with the seasons, so their days compare less well."
        )
    if any(
        row.get(f"{m}_basis") == "year end only" for row in view.values() for m in ("dso", "dio")
    ):
        notes.append("Some days use the year-end balance only, which a seasonal peak can inflate.")
    return {
        "target": target,
        "fiscal_year_end": me["fiscal_year_end"],
        "revenue_usd": me.get("revenue_usd"),
        "cost": cost,
        "working_capital": {
            "levers": levers,
            "cash_release_conservative_usd": sum(
                e.get("cash_release_conservative_usd", 0.0) for e in levers.values()
            ),
            "cash_release_stretch_usd": sum(
                e.get("cash_release_stretch_usd", 0.0) for e in levers.values()
            ),
            "note": "Cash released once, not a yearly saving. Never add it to the cost view.",
        },
        "margin": margin,
        "companies": view,
        "shares": {k: {"conservative_pct": v[0], "stretch_pct": v[1]} for k, v in shares.items()},
        "params": params,
        "year_end_far": far,
        "notes": notes,
        "note": "Outside-in estimate from public filings: a starting point for a "
        "conversation, to be replaced with client data.",
    }
