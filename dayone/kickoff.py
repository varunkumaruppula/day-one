"""Day-Zero kickoff pack: the first-week fact base for a new case, by case type.

It reuses what the other tools compute and adds the company's profile and a five-year
table. Case types shape what goes in:

- cost: cost gaps against peers, value at stake, the track record on cost programs,
  employees and revenue per employee.
- growth: revenue growth against peers, sales and marketing and R&D shares over time.
- pricing: gross margin over time against peers, cost of revenue, tariff discussion.
- mna: deal years from the cash flow statement and write-downs from 8-Ks.

Every case type also gets the last year's turning-point filings, the first-week questions
and the data request from method/kickoff.md.
"""

from __future__ import annotations

from typing import Any

from .method import parse_tables
from .proof import series

CASE_TYPES = ("cost", "growth", "pricing", "mna")
LABEL = "Draft for consultant review. Not investment advice."


def lists_from(text: str | None, case_type: str) -> tuple[list[str], list[str]]:
    questions, requests = [], []
    for table in parse_tables(text or ""):
        for row in table:
            if row.get("Case type", "").strip() != case_type:
                continue
            if row.get("First-week question"):
                questions.append(row["First-week question"].strip())
            if row.get("Data request"):
                requests.append(row["Data request"].strip())
    return questions, requests


def five_years(company: Any) -> list[dict[str, Any]]:
    rows = []
    periods = list(reversed(company.periods[:5]))
    for i, period in enumerate(periods):
        values = period.values
        revenue = values.get("revenue")
        row: dict[str, Any] = {"end": period.end.isoformat(), "revenue_usd": revenue}
        if revenue:
            if "cost_of_revenue" in values:
                row["gross_margin_pct"] = 1 - values["cost_of_revenue"] / revenue
            if "operating_income" in values:
                row["op_margin_pct"] = values["operating_income"] / revenue
            prior = periods[i - 1].values.get("revenue") if i else None
            if prior:
                row["growth_pct"] = revenue / prior - 1
        rows.append(row)
    core = {r["end"].isoformat(): r["core_pct"] for r in series(company)}
    for row in rows:
        if row["end"] in core:
            row["core_pct"] = core[row["end"]]
    return rows


def cagr(company: Any, years: int = 3) -> float | None:
    periods = [p for p in company.periods if p.values.get("revenue")]
    if len(periods) <= years:
        return None
    return float(
        (periods[0].values["revenue"] / periods[years].values["revenue"]) ** (1 / years) - 1
    )


def trend(run: dict[str, Any], metric: str) -> list[dict[str, Any]]:
    """The target and the peer median for one metric, oldest year first."""
    out = []
    for key in ("p2", "p1", "p0"):
        st = run["stats"].get(key, {}).get(metric)
        if st and "target" in st:
            out.append({"period": key, "target_pct": st["target"], "median_pct": st["median"]})
    return out


def _usd(value: float) -> str:
    if abs(value) >= 1e9:
        return f"${value / 1e9:,.1f}bn"
    if abs(value) >= 1e6:
        return f"${value / 1e6:,.0f}m"
    return f"${value / 1e3:,.0f}k"


MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _year_end(mmdd: str | None) -> str:
    """'0131' -> 'January 31'."""
    if not mmdd or len(mmdd) != 4 or not mmdd.isdigit() or not 1 <= int(mmdd[:2]) <= 12:
        return "?"
    return f"{MONTHS[int(mmdd[:2]) - 1]} {int(mmdd[2:])}"


def _pct(value: float | None) -> str:
    return "" if value is None else f"{value * 100:.1f}%"


def render(facts: dict[str, Any]) -> str:
    p, years = facts["profile"], facts["years"]
    lines = [
        LABEL,
        "",
        f"# {facts['name']} ({facts['target']}): Day-Zero kickoff pack, {facts['case_type']} case",
        "",
        f"Public SEC filings to {facts['until']}. Peers: {', '.join(facts['peers'])}. "
        f"Benchmark run {facts['run_id']}.",
        "",
        "## The company",
        "",
        f"- Industry: {p.get('sic') or 'not given'}. Fiscal year ends {_year_end(p.get('fiscal_year_end'))}."  # noqa: E501
        f" Incorporated in {p.get('state') or '?'}. Listed on {', '.join(p.get('exchanges') or []) or '?'}.",  # noqa: E501
        "",
        "| Year to | Revenue | Growth | Gross margin | Operating margin | Core cost |",
        "|---|---|---|---|---|---|",
    ]
    for row in years:
        lines.append(
            f"| {row['end']} | {_usd(row['revenue_usd']) if row.get('revenue_usd') else ''} | "
            f"{_pct(row.get('growth_pct'))} | {_pct(row.get('gross_margin_pct'))} | "
            f"{_pct(row.get('op_margin_pct'))} | {_pct(row.get('core_pct'))} |"
        )
    lines += ["", "Core cost = sales and marketing + R&D + G&A, as a share of revenue.", ""]
    kind = facts["case_type"]
    if kind == "cost":
        lines += ["## Cost against peers", ""]
        for i, g in enumerate(facts.get("gaps", [])):
            lines.append(
                f"- **{g['name']}:** {g['target_pct'] * 100:.1f}% [r:kickoff.gaps.{i}.target_pct] of "  # noqa: E501
                f"revenue against a peer median of {g['median_pct'] * 100:.1f}% "
                f"[r:kickoff.gaps.{i}.median_pct], {g['gap_pts']:.1f} points [r:kickoff.gaps.{i}.gap_pts] above."  # noqa: E501
            )
        if not facts.get("gaps"):
            lines.append("- No cost line is above the peer median.")
        value = facts.get("value", {})
        if value.get("cost_conservative_usd"):
            lines.append(
                f"- Value at stake, a year: {_usd(value['cost_conservative_usd'])} "
                f"[r:kickoff.value.cost_conservative_usd] to {_usd(value['cost_stretch_usd'])} "
                "[r:kickoff.value.cost_stretch_usd]."
            )
        if value.get("cash_conservative_usd"):
            lines.append(
                f"- Working capital, once: {_usd(value['cash_conservative_usd'])} "
                "[r:kickoff.value.cash_conservative_usd]. Never added to the yearly view."
            )
        lines += ["", "## Track record on cost programs", ""]
        for i, r in enumerate(facts.get("record", [])[:4]):
            text = f"- {r['filed']} ({r['source']}): {r['verdict']}"
            if r.get("vs_peers_pts") is not None and r["verdict"] not in ("too early", "no data"):
                text += f", {r['vs_peers_pts']:+.1f} points [r:kickoff.record.{i}.vs_peers_pts] against peers"  # noqa: E501
            lines.append(text + ".")
        if not facts.get("record"):
            lines.append("- No cost programs in the last four years.")
        staff = facts.get("employees")
        if staff:
            lines += [
                "",
                f'Employees: "{staff["quote"]}" Revenue per employee: '
                f"{_usd(staff['revenue_per_employee_usd'])} [r:kickoff.employees.revenue_per_employee_usd].",  # noqa: E501
            ]
    elif kind == "growth":
        g = facts.get("cagr", {})
        lines += ["## Growth against peers", ""]
        if g.get("target_pct") is not None:
            lines.append(
                f"- Three-year revenue growth: {g['target_pct'] * 100:.1f}% a year "
                f"[r:kickoff.cagr.target_pct], against a peer median of "
                f"{g['peer_median_pct'] * 100:.1f}% [r:kickoff.cagr.peer_median_pct]."
            )
        for label, key in (("Sales and marketing", "sm_trend"), ("R&D", "rd_trend")):
            rows = facts.get(key, [])
            if rows:
                first, last = rows[0], rows[-1]
                lines.append(
                    f"- {label}: {first['target_pct'] * 100:.1f}% [r:kickoff.{key}.0.target_pct] of revenue "  # noqa: E501
                    f"then {last['target_pct'] * 100:.1f}% [r:kickoff.{key}.{len(rows) - 1}.target_pct] now; "  # noqa: E501
                    f"peer median now {last['median_pct'] * 100:.1f}% [r:kickoff.{key}.{len(rows) - 1}.median_pct]."  # noqa: E501
                )
    elif kind == "pricing":
        lines += ["## Margins and input costs", ""]
        rows = facts.get("gm_trend", [])
        if rows:
            first, last = rows[0], rows[-1]
            lines.append(
                f"- Gross margin: {first['target_pct'] * 100:.1f}% [r:kickoff.gm_trend.0.target_pct] then "  # noqa: E501
                f"{last['target_pct'] * 100:.1f}% [r:kickoff.gm_trend.{len(rows) - 1}.target_pct] now; peer "  # noqa: E501
                f"median now {last['median_pct'] * 100:.1f}% [r:kickoff.gm_trend.{len(rows) - 1}.median_pct]."  # noqa: E501
            )
        tariffs = facts.get("tariffs", {})
        lines.append(f"- Tariff mentions in the latest 10-K: {tariffs.get('hits', 0)}.")
        for quote in tariffs.get("quotes", [])[:2]:
            lines.append(f'  - "{quote}"')
    else:
        lines += ["## Deals and write-downs", ""]
        for i, d in enumerate(facts.get("deals", [])):
            lines.append(
                f"- Year to {d['end']}: {_usd(d['acquisitions_usd'])} [r:kickoff.deals.{i}.acquisitions_usd] "  # noqa: E501
                f"paid for acquisitions, {d['acquisitions_share_pct'] * 100:.0f}% "
                f"[r:kickoff.deals.{i}.acquisitions_share_pct] of revenue."
            )
        if not facts.get("deals"):
            lines.append("- No year with acquisitions above the method's threshold.")
        for event in facts.get("impairments", []):
            lines.append(
                f"- {event['filed']}: write-down (8-K Item 2.06), [filing]({event['url']})."
            )
    lines += ["", "## What changed in the last year", ""]
    for event in facts.get("events", [])[:6]:
        link = f" ([{event.get('form', 'filing')}]({event['url']}))" if event.get("url") else ""
        lines.append(f"- {event['filed']}: {event['signal'].replace('_', ' ')}{link}")
    if not facts.get("events"):
        lines.append("- No turning-point filings in the last year.")
    lines += ["", "## First-week questions", ""]
    lines += [f"{i}. {q}" for i, q in enumerate(facts.get("questions", []), start=1)]
    lines += ["", "## Data request", ""]
    lines += [f"- {r}" for r in facts.get("requests", [])]
    lines += ["", "Outside-in, from public filings. Replace with client data as it arrives."]
    return "\n".join(lines) + "\n"
