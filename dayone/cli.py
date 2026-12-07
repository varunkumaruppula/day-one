"""Command line for running Day-One without Claude: benchmarks, verification and audits.

dayone run CRM --peer-set software --evidence --out examples/crm
dayone verify <run_id> memo.md
dayone audit <run_id> --n 30 --out audit.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import sys
from datetime import date
from pathlib import Path

from .report import fmt_pct, fmt_usd
from .service import LABELS, DayOne
from .store import load_run, run_dir


def _print_summary(result: dict) -> None:
    p0 = result["stats"]["p0"]
    print(f"\nRun {result['meta']['run_id']}: {result['target']} vs {', '.join(result['peers'])}")
    print(
        f"Mode: {result['mode']}  |  {result['meta']['seconds']}s, "
        f"{result['meta']['sec_requests']} SEC requests\n"
    )
    print(f"{'Metric':42}{'Target':>9}{'Median':>9}{'Best Q':>9}{'Gap pts':>9}{'Rank':>8}")
    for metric in result["metrics"]:
        st = p0.get(metric)
        if st and "target" in st:
            print(
                f"{LABELS.get(metric, metric):42}{fmt_pct(st['target']):>9}"
                f"{fmt_pct(st['median']):>9}{fmt_pct(st['best_quartile']):>9}"
                f"{st['gap_pts']:>9.1f}{st['rank']:>5}/{st['of']}"
            )
    sizing = result["sizing"]
    if sizing["total_stretch_usd"] > 0:
        print(
            f"\nSavings range: {fmt_usd(sizing['total_conservative_usd'])} to "
            f"{fmt_usd(sizing['total_stretch_usd'])} a year"
        )
    else:
        print("\nNo sized cost line is above the peer median: no first-cut gap to size.")
    for flag in result["flags"]:
        print(f"  [{flag['type']}] {flag['ticker']}: {flag['detail']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dayone", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="benchmark a company against peers")
    run.add_argument("target")
    run.add_argument("--peers", nargs="*", default=[])
    run.add_argument("--peer-set", help="a set from method/peers.md")
    run.add_argument("--years", type=int, default=3)
    run.add_argument("--as-of", help="use only filings filed by this date (YYYY-MM-DD)")
    run.add_argument("--evidence", action="store_true", help="fetch MD&A quotes for the target")
    run.add_argument("--out", help="copy the run's outputs to this folder")
    verify = sub.add_parser("verify", help="check a draft against a run")
    verify.add_argument("run_id")
    verify.add_argument("draft")
    audit = sub.add_parser("audit", help="sample numbers to hand-check against the 10-Ks")
    audit.add_argument("run_id")
    audit.add_argument("--n", type=int, default=30)
    audit.add_argument("--seed", type=int, default=7)
    audit.add_argument("--out", default="audit.csv")
    args = parser.parse_args(argv)

    app = DayOne()
    if args.command == "run":
        peers = list(args.peers)
        if args.peer_set:
            peers += app.method.peer_sets[args.peer_set]
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
        result = app.run_benchmark(args.target, peers, args.years, None, as_of)
        run_id = result["meta"]["run_id"]
        if args.evidence:
            app.get_evidence(run_id, result["target"])
            result = load_run(run_id, app.root)
        _print_summary(result)
        if args.out:
            out = Path(args.out)
            shutil.copytree(run_dir(run_id, app.root), out, dirs_exist_ok=True)
            print(f"\nOutputs copied to {out}/")
        return 0
    if args.command == "verify":
        report = app.verify_pack(args.run_id, Path(args.draft).read_text(encoding="utf-8"))
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1
    if args.command == "audit":
        result = load_run(args.run_id, app.root)
        facts = [
            (ticker, period["end"], key, fact)
            for ticker in [result["target"], *result["peers"]]
            for period in result["companies"][ticker]["periods"]
            for key, fact in period["sources"].items()
        ]
        sample = random.Random(args.seed).sample(facts, min(args.n, len(facts)))
        with open(args.out, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "company",
                    "line",
                    "period_end",
                    "xbrl_tag",
                    "value_usd",
                    "accession",
                    "filing",
                    "value_in_10k_you_found",
                    "match_yes_no",
                ]
            )
            for ticker, end, key, fact in sample:
                writer.writerow(
                    [
                        ticker,
                        key,
                        end,
                        fact["tag"],
                        f"{fact['value']:.0f}",
                        fact["accn"],
                        fact["url"],
                        "",
                        "",
                    ]
                )
        print(f"Wrote {len(sample)} numbers to {args.out}. Check each against its 10-K.")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
