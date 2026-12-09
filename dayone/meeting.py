"""First-meeting brief: one checked page on a company before a partner's first meeting.

It puts together what the other tools found, so it adds no new math:

- the benchmark run (where costs stand against peers),
- value at stake (cost a year, working capital once),
- the Turning Point Radar's events for this company in the last year,
- Promise vs. Proof (how its past cost programs went),
- three questions, picked from method/meeting.md by what the data shows.

Every number on the page carries a tag into the saved study, so the page is checked the
same way as a memo.
"""

from __future__ import annotations

from typing import Any

from .method import parse_tables

LABEL = "Draft for consultant review. Not investment advice."
LINE_NAMES = {
    "cost_of_revenue": "Cost of revenue",
    "sm": "Sales and marketing",
    "ga": "General and administrative",
    "sga": "SG&A",
    "rd": "Research and development",
    "other_opex": "Other operating items",
}
EVENT_WORDS = {
    "ceo_change": "CEO change",
    "cfo_change": "CFO change",
    "other_top_change": "other top-role change",
    "restructuring": "restructuring",
    "impairment": "write-down",
    "deal_completed": "deal completed",
    "restatement": "restatement",
    "activist_stake": "activist stake (13D)",
}


def questions_from(text: str | None) -> dict[str, str]:
    table: dict[str, str] = {}
    for rows in parse_tables(text or ""):
        for row in rows:
            if row.get("Topic") and row.get("Question"):
                table[row["Topic"].strip()] = row["Question"].strip()
    return table


def compose(
    run: dict[str, Any],
    stake: dict[str, Any],
    events: list[dict[str, Any]],
    programs: list[dict[str, Any]],
    radar_metrics: dict[str, Any],
    question_table: dict[str, str],
) -> dict[str, Any]:
    """The facts the page states, in one dictionary the page's tags point into."""
    target = run["target"]
    company = run["companies"][target]
    latest, prior = company["periods"][0], (company["periods"][1:2] or [None])[0]
    values = latest["values"]
    snapshot: dict[str, Any] = {"fiscal_year_end": latest["end"], "revenue_usd": values["revenue"]}
    if prior and prior["values"].get("revenue"):
        snapshot["revenue_growth_pct"] = values["revenue"] / prior["values"]["revenue"] - 1
    margin = run["stats"].get("p0", {}).get("operating_margin_pct", {})
    if "target" in margin:
        snapshot["op_margin_pct"] = margin["target"]
        snapshot["peer_op_margin_pct"] = margin["median"]
    gaps = []
    for key, line in run["sizing"]["lines"].items():
        if line.get("gap_pts", 0) > 0 and "target_pct" in line:
            gaps.append(
                {
                    "key": key,
                    "name": LINE_NAMES.get(key, line.get("bucket", key)),
                    "target_pct": line["target_pct"],
                    "median_pct": line["median_pct"],
                    "gap_pts": line["gap_pts"],
                    "sized": bool(line.get("sized")),
                    "conservative_usd": line.get("conservative_usd", 0.0),
                    "stretch_usd": line.get("stretch_usd", 0.0),
                }
            )
    gaps.sort(key=lambda g: -g["gap_pts"])
    wc = stake.get("working_capital", {})
    levers = {
        k: v for k, v in wc.get("levers", {}).items() if v.get("cash_release_conservative_usd")
    }
    value = {
        "cost_conservative_usd": stake.get("cost", {}).get("conservative_usd", 0.0),
        "cost_stretch_usd": stake.get("cost", {}).get("stretch_usd", 0.0),
        "cash_conservative_usd": wc.get("cash_release_conservative_usd", 0.0),
        "cash_stretch_usd": wc.get("cash_release_stretch_usd", 0.0),
        "levers": levers,
    }
    record = [
        {
            "filed": p["filed"],
            "source": p.get("source", ""),
            "verdict": p["verdict"],
            "headline": p.get("headline", {}),
            "url": p.get("url", ""),
            "charges_pct": p.get("charges_pct", 0.0),
            "latest_vs_peers_pts": (p.get("latest") or p.get("next") or {}).get("vs_peers_pts"),
        }
        for p in programs
    ]
    topics = _topics(events, record, gaps, levers, radar_metrics)
    asked = [{"topic": t, "question": question_table[t]} for t in topics if t in question_table]
    events = sorted(events, key=lambda e: e["filed"], reverse=True)
    return {
        "target": target,
        "name": company["name"],
        "peers": run["peers"],
        "run_id": run["meta"]["run_id"],
        "snapshot": snapshot,
        "gaps": gaps[:3],
        "value": value,
        "events": events,
        "track_record": record,
        "questions": asked[:3],
        "untrusted_text": True,
    }


def _topics(
    events: list[dict[str, Any]],
    record: list[dict[str, Any]],
    gaps: list[dict[str, Any]],
    levers: dict[str, Any],
    radar_metrics: dict[str, Any],
) -> list[str]:
    kinds = {e["signal"] for e in events}
    topics = [k for k in ("ceo_change", "cfo_change", "activist_stake") if k in kinds]
    if "restructuring" in kinds:
        topics.append("restructuring")
    judged = [r for r in record if r["verdict"] not in ("too early", "no data")]
    if judged:
        weak = judged[0]["verdict"] in ("no clear edge", "faded")
        strong = judged[0]["verdict"] in ("kept costs down", "late gain")
        topics += ["weak_track_record"] if weak else ["strong_track_record"] if strong else []
    topics += [g["key"] for g in gaps if g["key"] != "rd"][:2]
    topics += [k for k in ("dso", "dio") if k in levers]
    if radar_metrics.get("margin_vs_peers_pts", 0.0) <= -2:
        topics.append("margin_fall")
    if "impairment" in kinds:
        topics.append("impairment")
    return list(dict.fromkeys(topics))


def _usd(value: float) -> str:
    return f"${value / 1e9:.1f} billion" if abs(value) >= 1e9 else f"${value / 1e6:,.0f} million"


def render(facts: dict[str, Any], since: str, until: str) -> str:
    """The page, in Markdown, with every number tagged into the study."""
    s = facts["snapshot"]
    lines = [
        LABEL,
        "",
        f"# {facts['name']} ({facts['target']}): first-meeting brief",
        "",
        f"Public SEC filings to {until}. Peers: {', '.join(facts['peers'])}. "
        f"Benchmark run {facts['run_id']}.",
        "",
        "## The company today",
        "",
    ]
    revenue = f"Revenue was {_usd(s['revenue_usd'])} [r:meeting.snapshot.revenue_usd] in the "
    revenue += f"year to {s['fiscal_year_end']}"
    if "revenue_growth_pct" in s:
        growth = s["revenue_growth_pct"] * 100
        revenue += (
            f", up {growth:.1f}% [r:meeting.snapshot.revenue_growth_pct]"
            if growth >= 0
            else f", a change of {growth:.1f}% [r:meeting.snapshot.revenue_growth_pct]"
        )
    lines.append(f"- {revenue}.")
    if "op_margin_pct" in s:
        lines.append(
            f"- Operating margin was {s['op_margin_pct'] * 100:.1f}% "
            f"[r:meeting.snapshot.op_margin_pct], against a peer median of "
            f"{s['peer_op_margin_pct'] * 100:.1f}% [r:meeting.snapshot.peer_op_margin_pct]."
        )
    lines += ["", "## Where costs stand against peers", ""]
    if not facts["gaps"]:
        lines.append("- No cost line is above the peer median.")
    for i, g in enumerate(facts["gaps"]):
        tag = f"meeting.gaps.{i}"
        text = (
            f"- **{g['name']}:** {g['target_pct'] * 100:.1f}% [r:{tag}.target_pct] of revenue, "
            f"against a peer median of {g['median_pct'] * 100:.1f}% [r:{tag}.median_pct]: "
            f"{g['gap_pts']:.1f} points [r:{tag}.gap_pts] above."
        )
        if g["sized"] and g["conservative_usd"]:
            text += (
                f" Conservative value {_usd(g['conservative_usd'])} [r:{tag}.conservative_usd]"
                " a year."
            )
        elif not g["sized"]:
            text += " Not sized on day one (see the method)."
        lines.append(text)
    lines += ["", f"## What changed from {since} to {until}", ""]
    if not facts["events"]:
        lines.append("- No turning-point filings in this window.")
    for event in facts["events"][:5]:
        what = EVENT_WORDS.get(event["signal"], event["signal"])
        quote = f': "{nested(_short(event["quote"]))}"' if event.get("quote") else ""
        link = f" ([{event.get('form', 'filing')}]({event['url']}))" if event.get("url") else ""
        lines.append(f"- {event['filed']}, {what}{quote}{link}")
    lines += ["", "## Track record on cost programs", ""]
    if not facts["track_record"]:
        lines.append("- No announced cost programs in the last four years.")
    for i, r in enumerate(facts["track_record"][:4]):
        if r["source"] == "8-K":
            text = f"- Announced {r['filed']} ([8-K]({r['url']})): {r['verdict']}"
        else:
            text = (
                f"- Year to {r['filed']}, restructuring charges of {r['charges_pct'] * 100:.1f}% "
                f"[r:meeting.track_record.{i}.charges_pct] of revenue: {r['verdict']}"
            )
        if r["latest_vs_peers_pts"] is not None and r["verdict"] not in ("too early", "no data"):
            text += (
                f", core cost {r['latest_vs_peers_pts']:+.1f} points "
                f"[r:meeting.track_record.{i}.latest_vs_peers_pts] against the peers' change"
            )
        lines.append(text + ".")
    v = facts["value"]
    lines += ["", "## What closing the gaps could be worth", ""]
    if v["cost_conservative_usd"] > 0:
        lines.append(
            f"- **Cost, a year:** {_usd(v['cost_conservative_usd'])} "
            "[r:meeting.value.cost_conservative_usd] to "
            f"{_usd(v['cost_stretch_usd'])} [r:meeting.value.cost_stretch_usd]."
        )
    else:
        lines.append("- **Cost:** no sized line is above the peer median, so no cost prize.")
    if v["cash_conservative_usd"]:
        lines.append(
            f"- **Working capital, once:** {_usd(v['cash_conservative_usd'])} "
            "[r:meeting.value.cash_conservative_usd] to "
            f"{_usd(v['cash_stretch_usd'])} [r:meeting.value.cash_stretch_usd]."
        )
    if v["cost_conservative_usd"] > 0 and v["cash_conservative_usd"]:
        lines.append("- The two are never added: one is a yearly saving, the other cash once.")
    lines += ["", "## Questions to open with", ""]
    for i, q in enumerate(facts["questions"], start=1):
        lines.append(f"{i}. {q['question']}")
    lines += [
        "",
        "Outside-in, from public filings: a starting point for a conversation, not a "
        "conclusion. Events are described by role.",
    ]
    return "\n".join(lines) + "\n"


def nested(quote: str) -> str:
    """Write the filing's own double quotes as single ones inside our quotation marks."""
    return quote.replace("“", "‘").replace("”", "’").replace('"', "’")


def _short(quote: str, words: int = 30) -> str:
    """A quote cut at a word boundary; the cut is marked so the checker reads the parts."""
    parts = quote.split()
    return quote if len(parts) <= words else " ".join(parts[:words]) + " …"
