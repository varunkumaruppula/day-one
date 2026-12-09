"""Benchmark analyst: answer a financial benchmark question across public companies, from
the SEC's XBRL frames (one file per tag and calendar year, with every filer's value).

A question becomes: a metric (a line from method/taxonomy.md, alone or as a share of
revenue), a calendar year, and a set of companies (tickers, a peer set, or every filer
above a revenue floor). The answer is a table, the spread (median and quartiles) and a
chart, with every value linked to the filing it came from.

Frames map each company's fiscal year to the calendar year it mostly covers, so a year
that ends on January 31, 2026 is in CY2025.
"""

from __future__ import annotations

import html
import statistics
from typing import Any

from .links import filing_index_url
from .method import Method

FRAMES_URL = "https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/CY{year}.json"
MAX_BARS = 40


def frame_values(sec: Any, tags: list[str], year: int) -> dict[int, dict[str, Any]]:
    """Each filer's value for the first tag (in preference order) that it reports."""
    values: dict[int, dict[str, Any]] = {}
    for tag in tags:
        try:
            data = sec.get_json(FRAMES_URL.format(tag=tag, year=year), max_age_days=7)
        except Exception:  # noqa: BLE001 - a tag with no frame for that year
            continue
        for row in data.get("data", []):
            cik = int(row["cik"])
            if cik not in values:
                values[cik] = {
                    "value": float(row["val"]),
                    "tag": tag,
                    "accn": row["accn"],
                    "end": row.get("end", ""),
                    "name": row.get("entityName", ""),
                }
    return values


def benchmark_question(
    sec: Any,
    method: Method,
    metric: str,
    year: int,
    tickers: list[str] | None = None,
    min_revenue: float | None = None,
    per_revenue: bool = True,
) -> dict[str, Any]:
    """The metric for each company in the set, its spread and a chart."""
    if metric not in method.buckets:
        raise ValueError(f"unknown metric; choose from {sorted(method.buckets)}")
    if not 2009 <= year <= 2100:
        raise ValueError("give a calendar year from 2009")
    known = sec.tickers()
    by_cik = {info["cik"]: ticker for ticker, info in known.items()}
    numerator = frame_values(sec, method.buckets[metric].tags, year)
    revenue = frame_values(sec, method.buckets["revenue"].tags, year)
    if tickers:
        wanted = {known[t]["cik"]: t for t in (x.upper() for x in tickers) if t in known}
    else:
        floor = min_revenue if min_revenue is not None else 1e9
        wanted = {cik: by_cik.get(cik, "") for cik, r in revenue.items() if r["value"] >= floor}
    rows = []
    for cik, ticker in wanted.items():
        top = numerator.get(cik)
        base = revenue.get(cik)
        if top is None or (per_revenue and (base is None or base["value"] <= 0)):
            continue
        value = top["value"] / base["value"] if per_revenue and base else top["value"]
        rows.append(
            {
                "ticker": ticker,
                "cik": cik,
                "name": top["name"],
                "value": value,
                "numerator_usd": top["value"],
                "revenue_usd": base["value"] if base else None,
                "tag": top["tag"],
                "period_end": top["end"],
                "url": filing_index_url(cik, top["accn"]),
            }
        )
    rows.sort(key=lambda r: -r["value"])
    values = [r["value"] for r in rows]
    stats: dict[str, Any] = {"n": len(values)}
    if len(values) >= 2:
        quartiles = statistics.quantiles(values, n=4)
        stats.update(
            {
                "median": statistics.median(values),
                "p25": quartiles[0],
                "p75": quartiles[2],
                "min": min(values),
                "max": max(values),
            }
        )
    key = f"{metric}_pct" if per_revenue else f"{metric}_usd"
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
        row[key] = row.pop("value")
    for name in ("median", "p25", "p75", "min", "max"):
        if name in stats:
            stats[f"{name}_{'pct' if per_revenue else 'usd'}"] = stats.pop(name)
    missing = sorted(t for c, t in wanted.items() if t and c not in {r["cik"] for r in rows})
    label = method.buckets[metric].name + (" as a share of revenue" if per_revenue else "")
    return {
        "question": f"{label}, calendar year {year}",
        "metric": metric,
        "measure": key,
        "year": year,
        "per_revenue": per_revenue,
        "companies": rows,
        "stats": stats,
        "missing": missing,
        "tags": {
            "numerator": method.buckets[metric].tags,
            "revenue": method.buckets["revenue"].tags,
        },
        "note": "From the SEC's XBRL frames: each company's own tagged value for the calendar "
        "year its fiscal year mostly covers. Companies that tag the line differently are left "
        "out (see missing).",
    }


def chart_svg(report: dict[str, Any], highlight: list[str] | None = None) -> str:
    """A sorted bar chart with the median marked, every bar labeled with its value."""
    rows = report["companies"][:MAX_BARS]
    key, pct = report["measure"], report["per_revenue"]
    if not rows:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="40">'
            '<text x="10" y="25">No data</text></svg>'
        )
    top = max(abs(r[key]) for r in rows) or 1.0
    bar_h, left, width = 22, 210, 420
    height = 60 + bar_h * len(rows)
    fmt = (lambda v: f"{v:.1%}") if pct else (lambda v: f"${v / 1e9:,.1f}B")
    marks = set(highlight or [])
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + width + 90}" height="{height}" '
        'font-family="sans-serif" font-size="12">',
        '<text x="10" y="20" font-size="14" font-weight="bold">'
        f"{html.escape(report['question'])}</text>",
    ]
    for i, row in enumerate(rows):
        y = 40 + i * bar_h
        w = max(1.0, abs(row[key]) / top * width)
        color = "#1f6feb" if row["ticker"] in marks else "#8c959f"
        label = html.escape(f"{row['ticker'] or row['name'][:24]}")
        parts.append(f'<text x="{left - 8}" y="{y + 15}" text-anchor="end">{label}</text>')
        parts.append(
            f'<rect x="{left}" y="{y + 3}" width="{w:.1f}" height="{bar_h - 6}" fill="{color}"/>'
        )
        parts.append(f'<text x="{left + w + 6:.1f}" y="{y + 15}">{fmt(row[key])}</text>')
    median_key = f"median_{'pct' if pct else 'usd'}"
    if median_key in report["stats"]:
        x = left + abs(report["stats"][median_key]) / top * width
        parts.append(
            f'<line x1="{x:.1f}" y1="34" x2="{x:.1f}" y2="{height - 16}" stroke="#cf222e" '
            'stroke-dasharray="4 3"/>'
        )
        parts.append(
            f'<text x="{x + 4:.1f}" y="{height - 4}" fill="#cf222e">median '
            f"{fmt(report['stats'][median_key])}</text>"
        )
    parts.append("</svg>")
    return "\n".join(parts)
