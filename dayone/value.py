"""Value Assurance: track a transformation's initiatives from idea to the P&L.

From an initiative tracker (one row per initiative) and monthly savings (one row per
initiative and month), it works out:

- the risk-adjusted forecast: each target times the chance its stage lands (method/value.md),
- the run rate already in the P&L,
- flags: late, under-delivering, stalled, booked early,
- a weekly update, with every number tagged so it can be checked.

It is built for the client's own tracker. The example uses made-up data for a fictional
company, and every output says so.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from .method import parse_tables

STAGES = ("L0", "L1", "L2", "L3", "L4", "L5")
DEFAULT_CHANCE = {"L0": 0.1, "L1": 0.25, "L2": 0.5, "L3": 0.75, "L4": 0.9, "L5": 1.0}
DEFAULT_PARAMS = {"stalled_days": 60.0, "under_delivery": 0.15, "run_rate_months": 3.0}
TRACKER_COLUMNS = (
    "id",
    "initiative",
    "lever",
    "owner_role",
    "stage",
    "stage_since",
    "planned_l5",
    "target_usd",
)


def rules_from(text: str | None) -> tuple[dict[str, float], dict[str, float]]:
    chance, params = dict(DEFAULT_CHANCE), dict(DEFAULT_PARAMS)
    for table in parse_tables(text or ""):
        for row in table:
            stage, odds = row.get("Stage", "").strip(), row.get("Chance it lands", "").strip()
            if stage in chance and odds:
                chance[stage] = float(odds.rstrip("%")) / 100
            name, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if name in params and value:
                params[name] = (
                    float(value.rstrip("%")) / 100 if value.endswith("%") else float(value)
                )
    return chance, params


def read_tracker(path: Path) -> list[dict[str, Any]]:
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("the tracker is empty")
    missing = [c for c in TRACKER_COLUMNS if c not in rows[0]]
    if missing:
        raise ValueError(f"the tracker needs columns {missing}")
    out = []
    for row in rows:
        if row["stage"] not in STAGES:
            raise ValueError(f"{row['id']}: stage must be one of {STAGES}")
        out.append(
            {
                **row,
                "target_usd": float(row["target_usd"]),
                "stage_since": date.fromisoformat(row["stage_since"]),
                "planned_l5": date.fromisoformat(row["planned_l5"]),
            }
        )
    return out


def read_actuals(path: Path) -> dict[str, dict[str, float]]:
    """{initiative id: {month (YYYY-MM): savings in the P&L that month}}."""
    actuals: dict[str, dict[str, float]] = defaultdict(dict)
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            actuals[row["id"]][row["month"]] = float(row["savings_usd"])
    return dict(actuals)


def assess(
    tracker: list[dict[str, Any]],
    actuals: dict[str, dict[str, float]],
    today: date,
    method_text: str | None = None,
    made_up: bool = False,
) -> dict[str, Any]:
    chance, params = rules_from(method_text)
    months = int(params["run_rate_months"])
    rows = []
    for item in tracker:
        history = actuals.get(item["id"], {})
        recent = [history[m] for m in sorted(history)[-months:]]
        run_rate = sum(recent) / len(recent) * 12 if recent else 0.0
        flags = []
        if item["planned_l5"] < today and item["stage"] != "L5":
            flags.append("late")
        if item["stage"] == "L5" and run_rate < item["target_usd"] * (1 - params["under_delivery"]):
            flags.append("under-delivering")
        if (today - item["stage_since"]).days > params["stalled_days"] and item["stage"] != "L5":
            flags.append("stalled")
        if history and STAGES.index(item["stage"]) < STAGES.index("L4"):
            flags.append("booked early")
        rows.append(
            {
                "id": item["id"],
                "initiative": item["initiative"],
                "lever": item["lever"],
                "owner_role": item["owner_role"],
                "stage": item["stage"],
                "target_usd": item["target_usd"],
                "chance_pct": chance[item["stage"]],
                "forecast_usd": item["target_usd"] * chance[item["stage"]],
                "run_rate_usd": run_rate,
                "planned_l5": item["planned_l5"].isoformat(),
                "days_in_stage": (today - item["stage_since"]).days,
                "flags": flags,
            }
        )
    by_stage = {
        s: {
            "initiatives": sum(1 for r in rows if r["stage"] == s),
            "target_usd": sum(r["target_usd"] for r in rows if r["stage"] == s),
            "forecast_usd": sum(r["forecast_usd"] for r in rows if r["stage"] == s),
        }
        for s in STAGES
    }
    by_lever: dict[str, dict[str, float]] = defaultdict(
        lambda: {"target_usd": 0.0, "forecast_usd": 0.0}
    )
    for r in rows:
        by_lever[r["lever"]]["target_usd"] += r["target_usd"]
        by_lever[r["lever"]]["forecast_usd"] += r["forecast_usd"]
    target = sum(r["target_usd"] for r in rows)
    forecast = sum(r["forecast_usd"] for r in rows)
    in_pl = sum(r["run_rate_usd"] for r in rows)
    order = {"late": 0, "under-delivering": 1, "stalled": 2, "booked early": 3}
    flagged = sorted(
        (r for r in rows if r["flags"]),
        key=lambda r: (min(order[f] for f in r["flags"]), -r["target_usd"]),
    )
    return {
        "as_of": today.isoformat(),
        "made_up_data": made_up,
        "totals": {
            "initiatives": len(rows),
            "target_usd": target,
            "forecast_usd": forecast,
            "forecast_share_pct": forecast / target if target else 0.0,
            "run_rate_in_pl_usd": in_pl,
            "run_rate_share_pct": in_pl / target if target else 0.0,
            "flagged": len(flagged),
        },
        "by_stage": by_stage,
        "by_lever": dict(by_lever),
        "initiatives": rows,
        "flagged": [r["id"] for r in flagged],
        "chance": chance,
        "params": params,
        "note": "Forecast = each target times the chance its stage lands. Run rate = the "
        f"average of the last {months} months of savings in the P&L, times 12.",
    }


def _usd(value: float) -> str:
    return f"${value / 1e6:,.1f} million"


def weekly_update(report: dict[str, Any], company: str) -> str:
    """The weekly update, with every number tagged into the saved assessment."""
    t = report["totals"]
    rows = {r["id"]: (i, r) for i, r in enumerate(report["initiatives"])}
    lines = ["Draft for consultant review. Not investment advice."]
    if report["made_up_data"]:
        lines.append(f"Made-up data: {company} is a fictional company.")
    lines += [
        "",
        f"# {company}: transformation update, week of {report['as_of']}",
        "",
        "## Where we stand",
        "",
        f"- {t['initiatives']} initiatives with a target of {_usd(t['target_usd'])} "
        "[r:value.totals.target_usd] a year.",
        f"- Risk-adjusted forecast: {_usd(t['forecast_usd'])} [r:value.totals.forecast_usd], "
        f"{t['forecast_share_pct'] * 100:.0f}% [r:value.totals.forecast_share_pct] of target.",
        f"- Already in the P&L: {_usd(t['run_rate_in_pl_usd'])} [r:value.totals.run_rate_in_pl_usd]"
        f" a year at the current run rate, {t['run_rate_share_pct'] * 100:.0f}% "
        "[r:value.totals.run_rate_share_pct] of target.",
        "",
        "## By stage",
        "",
        "| Stage | Initiatives | Target | Forecast |",
        "|---|---|---|---|",
    ]
    for stage, row in report["by_stage"].items():
        if row["initiatives"]:
            lines.append(
                f"| {stage} | {row['initiatives']} | {_usd(row['target_usd'])} "
                f"[r:value.by_stage.{stage}.target_usd] | {_usd(row['forecast_usd'])} "
                f"[r:value.by_stage.{stage}.forecast_usd] |"
            )
    lines += ["", "## Needs attention", ""]
    if not report["flagged"]:
        lines.append("- Nothing flagged this week.")
    for ident in report["flagged"][:6]:
        i, r = rows[ident]
        lines.append(
            f"- **{r['initiative']}** ({r['owner_role']}, {r['stage']}): {', '.join(r['flags'])}. "
            f"Target {_usd(r['target_usd'])} [r:value.initiatives.{i}.target_usd]; run rate "
            f"{_usd(r['run_rate_usd'])} [r:value.initiatives.{i}.run_rate_usd]."
        )
    landed = [r for r in report["initiatives"] if r["stage"] == "L5" and not r["flags"]]
    lines += ["", "## Landed and on track", ""]
    lines += [f"- {r['initiative']} ({r['lever']})" for r in landed] or ["- None yet."]
    lines += ["", "Forecast = target times the chance its stage lands (see the method)."]
    return "\n".join(lines) + "\n"
