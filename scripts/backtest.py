"""Point-in-time backtest: did the gaps Day-One flagged on a past date close later?

For each company in a peer set, run the benchmark with only the filings filed by
--as-of, then compare each company's gap to the peer median at that time with how
much the same ratio changed by its latest fiscal year. A Spearman rank correlation
summarizes the relationship. The sample is small: read it as directional evidence,
not proof, and remember that companies above the median also tend to move back
toward it (regression to the mean).

    uv run python scripts/backtest.py --peer-set software --as-of 2023-01-03 --metric sm_pct
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import date
from pathlib import Path

from dayone.engine import build_company, peer_stats
from dayone.service import DayOne


def spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        result = [0.0] * len(values)
        for rank, i in enumerate(order, start=1):
            result[i] = float(rank)
        return result

    rx, ry = ranks(xs), ranks(ys)
    mean_x, mean_y = statistics.fmean(rx), statistics.fmean(ry)
    cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry, strict=True))
    var_x = sum((a - mean_x) ** 2 for a in rx)
    var_y = sum((b - mean_y) ** 2 for b in ry)
    return cov / (var_x * var_y) ** 0.5


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--peer-set", default="software")
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--metric", default="sm_pct")
    parser.add_argument("--out")
    args = parser.parse_args()

    app = DayOne()
    as_of = date.fromisoformat(args.as_of)
    tickers = app.method.peer_sets[args.peer_set]
    then, now = {}, {}
    for ticker in tickers:
        info = app.resolve(ticker)
        facts = app.sec.companyfacts(info["cik"])
        then[ticker] = build_company(facts, ticker, info["cik"], info["name"], app.method, 2, as_of)
        now[ticker] = build_company(facts, ticker, info["cik"], info["name"], app.method, 1)

    rows = []
    for ticker in tickers:
        others = {t: c.periods[0] for t, c in then.items() if t != ticker}
        st = peer_stats(then[ticker].periods[0], others, args.metric)
        later = now[ticker].periods[0].ratios.get(args.metric)
        if st is None or "target" not in st or later is None:
            continue
        rows.append(
            {
                "ticker": ticker,
                "year_then": then[ticker].periods[0].end.isoformat(),
                "value_then": st["target"],
                "peer_median_then": st["median"],
                "gap_then_pts": st["gap_pts"],
                "year_latest": now[ticker].periods[0].end.isoformat(),
                "value_latest": later,
                "change_pts": (later - st["target"]) * 100,
            }
        )
    rho = spearman([r["gap_then_pts"] for r in rows], [r["change_pts"] for r in rows])
    print(f"\n{args.metric} as of {as_of}: gap to peer median then vs change since\n")
    print(
        f"{'Ticker':8}{'Year then':>12}{'Then':>8}{'Median':>8}{'Gap':>7}"
        f"{'Latest year':>13}{'Latest':>8}{'Change':>8}"
    )
    for r in sorted(rows, key=lambda r: -r["gap_then_pts"]):
        print(
            f"{r['ticker']:8}{r['year_then']:>12}{r['value_then'] * 100:>7.1f}%"
            f"{r['peer_median_then'] * 100:>7.1f}%{r['gap_then_pts']:>7.1f}"
            f"{r['year_latest']:>13}{r['value_latest'] * 100:>7.1f}%{r['change_pts']:>8.1f}"
        )
    above = [r["change_pts"] for r in rows if r["gap_then_pts"] > 0]
    below = [r["change_pts"] for r in rows if r["gap_then_pts"] <= 0]
    print(f"\nSpearman rank correlation (gap then vs change since): {rho:.2f}  (n = {len(rows)})")
    if above and below:
        print(
            f"Average change, companies above the median then: {statistics.fmean(above):.1f} pts;"
            f" at or below: {statistics.fmean(below):.1f} pts"
        )
    if args.out:
        Path(args.out).write_text(
            json.dumps(
                {"as_of": args.as_of, "metric": args.metric, "spearman": rho, "rows": rows},
                indent=2,
            ),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
