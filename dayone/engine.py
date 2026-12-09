"""Pure benchmark math: company tables, ratios, peer statistics and sizing.

No network and no files: the same inputs always give the same outputs, which is what
makes every number reproducible and testable.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .facts import Fact, bucket_series
from .links import filing_index_url
from .method import Method

ENGINE_VERSION = "0.1.0"

HIGHER_IS_BETTER = frozenset({"gross_margin_pct", "operating_margin_pct"})
RATIO_KEYS = ("cost_of_revenue", "sm", "rd", "ga", "sga", "other_opex", "opex", "sbc")


class DataError(ValueError):
    """Raised when a company's filings lack the data a benchmark needs."""


@dataclass
class Period:
    end: date
    start: date
    values: dict[str, float]
    sources: dict[str, Fact]
    derived: list[str]
    ratios: dict[str, float]
    recon: dict[str, Any]


@dataclass
class CompanyData:
    ticker: str
    cik: int
    name: str
    periods: list[Period]  # latest first
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "cik": self.cik,
            "name": self.name,
            "notes": self.notes,
            "periods": [
                {
                    "end": p.end.isoformat(),
                    "start": p.start.isoformat(),
                    "values": p.values,
                    "derived": p.derived,
                    "ratios": p.ratios,
                    "recon": p.recon,
                    "sources": {
                        key: {**fact.to_dict(), "url": filing_index_url(self.cik, fact.accn)}
                        for key, fact in p.sources.items()
                    },
                }
                for p in self.periods
            ],
        }


def build_company(
    companyfacts: dict[str, Any],
    ticker: str,
    cik: int,
    name: str,
    method: Method,
    years: int = 3,
    as_of: date | None = None,
) -> CompanyData:
    """One company's last `years` fiscal years, mapped to the expert taxonomy."""
    series = {key: bucket_series(companyfacts, b.tags, as_of) for key, b in method.buckets.items()}
    revenue = series.get("revenue", {})
    if not revenue:
        raise DataError(f"{ticker}: no annual revenue found in its SEC XBRL data")
    tolerance = method.params.get("recon_tolerance", 0.01)
    periods = []
    for end in sorted(revenue, reverse=True)[:years]:
        values = {key: s[end].value for key, s in series.items() if end in s}
        sources = {key: s[end] for key, s in series.items() if end in s}
        periods.append(_period(end, revenue[end].start, values, sources, tolerance))
    company = CompanyData(ticker, cik, name, periods)
    latest = periods[0]
    has = latest.sources
    if "sm" in has and "ga" not in has and "sga" not in has:
        company.notes.append("reports sales and marketing but no G&A line; G&A sits in other items")
    if not ({"sm", "ga", "sga"} & has.keys()):
        company.notes.append(
            "no standard tag for SG&A (the company may use its own), so those "
            "costs fall into other operating items"
        )
    cost_tag = has.get("cost_of_revenue")
    if cost_tag and "ExcludingDepreciation" in cost_tag.tag:
        company.notes.append(
            "cost of revenue excludes depreciation, so its gross margin is not "
            "strictly like-for-like"
        )
    return company


def _period(
    end: date, start: date, values: dict[str, float], sources: dict[str, Fact], tolerance: float
) -> Period:
    derived: list[str] = []
    revenue = values["revenue"]
    split = "sm" in values and "ga" in values
    if split and "sga" not in values:
        values["sga"] = values["sm"] + values["ga"]
        derived.append("sga")
    if split:
        selling_admin = values["sm"] + values["ga"]
    elif "sga" in values:
        selling_admin = values["sga"]
    else:
        selling_admin = values.get("sm", 0.0) + values.get("ga", 0.0)
    mapped_opex = values.get("rd", 0.0) + selling_admin

    recon: dict[str, Any] = {"status": "not_checked"}
    if "cost_of_revenue" in values and "operating_income" in values:
        implied_opex = revenue - values["cost_of_revenue"] - values["operating_income"]
        residual = implied_opex - mapped_opex
        share = residual / revenue
        if abs(share) <= tolerance:
            status = "reconciles"
            values["other_opex"] = 0.0
        elif share > 0:
            status = "other_items"  # unmapped lines such as amortization or impairments
            values["other_opex"] = residual
            derived.append("other_opex")
        else:
            status = "over_mapped"  # mapped costs exceed the total: likely double counting
        values["opex"] = implied_opex
        derived.append("opex")
        recon = {"status": status, "residual_usd": residual, "residual_pct": share}

    ratios = {f"{key}_pct": values[key] / revenue for key in RATIO_KEYS if key in values}
    if "cost_of_revenue" in values:
        ratios["gross_margin_pct"] = 1 - values["cost_of_revenue"] / revenue
    if "operating_income" in values:
        ratios["operating_margin_pct"] = values["operating_income"] / revenue
    return Period(end, start, values, sources, derived, ratios, recon)


def align_periods(
    target: CompanyData, peer: CompanyData, tolerance_days: float
) -> list[Period | None]:
    """For each target period, the peer period whose end date is closest (each used once).

    Fiscal years end in different months (Costco in August, Target in January), so a
    peer's year is matched to the target's by date, not by its fiscal-year label.
    """
    used: set[date] = set()
    aligned: list[Period | None] = []
    for tp in target.periods:
        candidates = [pp for pp in peer.periods if pp.end not in used]
        best = min(candidates, key=lambda pp: abs((pp.end - tp.end).days), default=None)
        if best is not None and abs((best.end - tp.end).days) <= tolerance_days:
            used.add(best.end)
            aligned.append(best)
        else:
            aligned.append(None)
    return aligned


def peer_stats(
    target_period: Period | None, peer_periods: dict[str, Period | None], metric: str
) -> dict[str, Any] | None:
    """Median, quartiles and the target's position for one metric in one period."""
    values = {
        ticker: period.ratios[metric]
        for ticker, period in peer_periods.items()
        if period is not None
        and metric in period.ratios
        and period.recon.get("status") != "over_mapped"
    }
    if len(values) < 2:
        return None
    # method="inclusive" matches Excel's QUARTILE.INC, so the workbook agrees with the engine
    p25, median, p75 = statistics.quantiles(list(values.values()), n=4, method="inclusive")
    best = p75 if metric in HIGHER_IS_BETTER else p25
    out: dict[str, Any] = {
        "median": median,
        "p25": p25,
        "p75": p75,
        "best_quartile": best,
        "n": len(values),
        "min": min(values.values()),
        "max": max(values.values()),
        "peers": values,
    }
    if target_period is not None and metric in target_period.ratios:
        value = target_period.ratios[metric]
        ranked = sorted([*values.values(), value], reverse=True)
        out.update(
            target=value,
            gap_pts=(value - median) * 100,
            gap_to_best_pts=(value - best) * 100,
            rank=ranked.index(value) + 1,  # 1 = highest value in the set
            of=len(ranked),
        )
    return out


def _recon_flags(ticker: str, period: Period, notes: list[str]) -> list[dict[str, str]]:
    flags: list[dict[str, str]] = []
    status = period.recon.get("status")
    if status == "over_mapped":
        flags.append(
            {
                "type": "over_mapped",
                "ticker": ticker,
                "detail": "mapped costs exceed "
                "the reported total, so the taxonomy may double count; left out of peer "
                "statistics",
            }
        )
    elif status == "other_items":
        share = period.recon["residual_pct"] * 100
        flags.append(
            {
                "type": "other_items",
                "ticker": ticker,
                "detail": f"{share:.1f}% of "
                "revenue sits in operating lines outside the taxonomy (for example "
                "amortization or restructuring)",
            }
        )
    elif status == "not_checked":
        missing = [k for k in ("cost_of_revenue", "operating_income") if k not in period.values]
        flags.append(
            {
                "type": "not_reconciled",
                "ticker": ticker,
                "detail": "no standard tag "
                f"for {' and '.join(m.replace('_', ' ') for m in missing)} (the company "
                "may use its own tag), so its lines could not be reconciled",
            }
        )
    flags.extend({"type": "note", "ticker": ticker, "detail": note} for note in notes)
    return flags


def benchmark(
    target: CompanyData,
    peers: list[CompanyData],
    method: Method,
    shares: dict[str, float] | None = None,
    years: int = 3,
) -> dict[str, Any]:
    """Compare a target with its peers and size the gaps. Returns plain JSON-ready data."""
    tolerance = method.params.get("stale_period_days", 200)
    target_periods = target.periods[:years]
    trimmed = CompanyData(target.ticker, target.cik, target.name, target_periods, target.notes)
    flags = _recon_flags(target.ticker, target_periods[0], target.notes)

    aligned: dict[str, list[Period | None]] = {}
    included: list[CompanyData] = []
    for peer in peers:
        periods = align_periods(trimmed, peer, tolerance)
        if periods[0] is None:
            flags.append(
                {
                    "type": "stale_peer",
                    "ticker": peer.ticker,
                    "detail": "no fiscal "
                    f"year ending within {tolerance:.0f} days of the target's latest year; "
                    "left out",
                }
            )
            continue
        aligned[peer.ticker] = periods
        included.append(peer)
        flags.extend(_recon_flags(peer.ticker, periods[0], peer.notes))

    def has_split(period: Period | None) -> bool:
        return period is not None and "sm" in period.sources and "ga" in period.sources

    split = has_split(target_periods[0]) and all(has_split(aligned[p.ticker][0]) for p in included)
    mode = "split" if split else "combined"
    if not split:
        missing = [target.ticker] if not has_split(target_periods[0]) else []
        missing += [p.ticker for p in included if not has_split(aligned[p.ticker][0])]
        flags.append(
            {
                "type": "combined_mode",
                "ticker": ", ".join(missing),
                "detail": "do not "
                "report sales and marketing and G&A separately, so everyone is compared "
                "on combined SG&A",
            }
        )
    if len(included) < int(method.params.get("min_peers", 5)):
        flags.append(
            {
                "type": "few_peers",
                "ticker": target.ticker,
                "detail": f"only {len(included)} peers in the comparison, so medians are fragile",
            }
        )

    metrics = ["cost_of_revenue_pct", "gross_margin_pct"]
    metrics += ["sm_pct", "ga_pct"] if split else []
    metrics += [
        "sga_pct",
        "rd_pct",
        "other_opex_pct",
        "opex_pct",
        "operating_margin_pct",
        "sbc_pct",
    ]
    stats: dict[str, dict[str, Any]] = {}
    for idx, target_period in enumerate(target_periods):
        peer_periods = {ticker: periods[idx] for ticker, periods in aligned.items()}
        period_stats = {}
        for metric in metrics:
            result = peer_stats(target_period, peer_periods, metric)
            if result is not None:
                period_stats[metric] = result
        stats[f"p{idx}"] = period_stats

    alignment = {
        ticker: [p.end.isoformat() if p else None for p in periods]
        for ticker, periods in aligned.items()
    }
    alignment[target.ticker] = [p.end.isoformat() for p in target_periods]
    sizing = size_gaps(trimmed, stats.get("p0", {}), method, shares or {}, mode)
    return {
        "target": target.ticker,
        "peers": [p.ticker for p in included],
        "mode": mode,
        "metrics": metrics,
        "alignment": alignment,
        "companies": {c.ticker: c.to_dict() for c in [trimmed, *peers]},
        "stats": stats,
        "sizing": sizing,
        "flags": flags,
    }


def size_gaps(
    target: CompanyData,
    stats: dict[str, Any],
    method: Method,
    shares: dict[str, float],
    mode: str,
) -> dict[str, Any]:
    """Savings range per cost line: close the gap to the median (conservative) or to the
    best quartile (stretch), times revenue, times the addressable share."""
    revenue = target.periods[0].values["revenue"]
    max_share = method.params.get("sense_check_max_share", 0.33)
    lines: dict[str, Any] = {}
    total_conservative = total_stretch = 0.0
    for key, rule in method.sizing.items():
        if (mode == "combined" and key in ("sm", "ga")) or (mode == "split" and key == "sga"):
            continue
        st = stats.get(f"{key}_pct")
        if st is None or "target" not in st:
            continue
        share = shares.get(key, rule.share)
        entry: dict[str, Any] = {
            "bucket": method.name(key),
            "sized": rule.sized,
            "share": share,
            "target_pct": st["target"],
            "median_pct": st["median"],
            "best_pct": st["best_quartile"],
            "gap_pts": st["gap_pts"],
        }
        if rule.sized and st["target"] > st["median"]:
            line_cost = target.periods[0].values[key]
            conservative = (st["target"] - st["median"]) * revenue * share
            stretch = (st["target"] - st["best_quartile"]) * revenue * share
            entry.update(
                conservative_usd=conservative,
                stretch_usd=stretch,
                line_cost_usd=line_cost,
                stretch_share_of_line=stretch / line_cost,
                sense_check="review" if stretch / line_cost > max_share else "ok",
            )
            total_conservative += conservative
            total_stretch += stretch
        elif rule.sized:
            entry["note"] = "at or below the peer median, so there is no gap to size"
        else:
            entry["note"] = "not sized on day one (see method/sizing.md)"
        lines[key] = entry
    return {
        "revenue_usd": revenue,
        "lines": lines,
        "total_conservative_usd": total_conservative,
        "total_stretch_usd": total_stretch,
    }


def leave_one_out(result: dict[str, Any], min_peers: int = 5) -> dict[str, Any]:
    """Drop each peer in turn and redo each line's median gap and conservative sizing.

    A gap that stays above the median whichever peer is dropped does not hang on one
    company. The spread shows how much the size of the gap depends on the peer choice.
    """
    sizing = result["sizing"]
    revenue = sizing["revenue_usd"]
    p0 = result["stats"].get("p0", {})
    lines: dict[str, Any] = {}
    for key, entry in sizing["lines"].items():
        st = p0.get(f"{key}_pct")
        if not st or "target" not in st or len(st["peers"]) < 3:
            continue
        sized = bool(entry.get("sized")) and entry.get("share", 0) > 0
        rows: list[dict[str, Any]] = []
        for left_out in sorted(st["peers"]):
            rest = [v for ticker, v in st["peers"].items() if ticker != left_out]
            median = statistics.median(rest)
            row: dict[str, Any] = {
                "left_out": left_out,
                "peers_left": len(rest),
                "median_pct": median,
                "gap_pts": (st["target"] - median) * 100,
            }
            if sized:
                row["conservative_usd"] = max(st["target"] - median, 0.0) * revenue * entry["share"]
            rows.append(row)
        gaps = [row["gap_pts"] for row in rows]
        above = st["gap_pts"] > 0
        moves = [abs(row["gap_pts"] - st["gap_pts"]) for row in rows]
        biggest = [
            row["left_out"]
            for row, move in zip(rows, moves, strict=True)
            if move >= max(moves) - 1e-9 and max(moves) > 1e-9  # empty: no peer moves it
        ]
        line: dict[str, Any] = {
            "bucket": entry["bucket"],
            "sized": sized,
            "gap_pts": st["gap_pts"],
            "low_gap_pts": min(gaps),
            "high_gap_pts": max(gaps),
            "same_side_every_time": all((g > 0) == above for g in gaps),
            "biggest_move_when_dropping": biggest,
            "fragile": len(st["peers"]) - 1 < min_peers,
            "rows": rows,
        }
        if sized:
            dollars = [row["conservative_usd"] for row in rows]
            line["low_conservative_usd"] = min(dollars)
            line["high_conservative_usd"] = max(dollars)
        lines[key] = line
    return {
        "run_id": result.get("meta", {}).get("run_id"),
        "min_peers": min_peers,
        "lines": lines,
        "note": "Each row drops one peer and recomputes the median. Fragile means fewer "
        "than the minimum peers remain after dropping one.",
    }
