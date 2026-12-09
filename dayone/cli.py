"""Command line for running Day-One without Claude: benchmarks, verification and audits.

dayone run CRM --peer-set software --evidence --out examples/crm
dayone verify <run_id> memo.md
dayone audit <run_id> --n 30 --out audit.csv
dayone crosscheck <run_id>                  (finds every number in the filed 10-Ks)
dayone robustness <run_id>                  (drops each peer in turn)
dayone radar <run_id>                       (restructuring 8-Ks by the run's companies)
dayone search "workforce reduction" --run <run_id>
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
from typing import Any

from . import factory
from .crosscheck import run_facts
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
    check = sub.add_parser("crosscheck", help="find every number of a run in the filed 10-Ks")
    check.add_argument("run_id")
    check.add_argument("--n", type=int, help="check a random sample (same rows as audit)")
    check.add_argument("--seed", type=int, default=7)
    check.add_argument("--out", default="crosscheck.csv")
    robust = sub.add_parser("robustness", help="drop each peer in turn and redo the gaps")
    robust.add_argument("run_id")
    radar = sub.add_parser("radar", help="restructuring 8-Ks (Item 2.05) by a run's companies")
    radar.add_argument("run_id")
    radar.add_argument("--years", type=int, default=3)
    search = sub.add_parser("search", help="find a phrase in companies' filings")
    search.add_argument("phrase")
    search.add_argument("--tickers", nargs="*")
    search.add_argument("--run", dest="run_id", help="search this run's companies")
    search.add_argument("--forms", nargs="*", help="default: 10-K 10-Q 8-K")
    search.add_argument("--years", type=int, default=3)
    search.add_argument("--limit", type=int, default=10)
    watch = sub.add_parser("watch", help="Turning Point Radar: companies at a turning point")
    watch.add_argument("--set", dest="peer_set", help="a peer set from method/peers.md")
    watch.add_argument("--tickers", nargs="*")
    watch.add_argument("--run", dest="run_id")
    watch.add_argument("--days", type=int)
    watch.add_argument("--out", default="radar.json")
    proof = sub.add_parser("proof", help="Promise vs. Proof: did announced cuts show up and last?")
    proof.add_argument("--set", dest="peer_set")
    proof.add_argument("--tickers", nargs="*")
    proof.add_argument("--run", dest="run_id")
    proof.add_argument("--years", type=int, default=4)
    proof.add_argument("--kind", default="cost", choices=["cost", "ai", "synergy"])
    proof.add_argument("--out", default="proof.csv")
    brief = sub.add_parser("verify-brief", help="check a draft against its saved study")
    brief.add_argument("study_id")
    brief.add_argument("file")
    brief.add_argument("--kind", default="radar", help="radar, baseline, meeting, scan, ...")
    deck = sub.add_parser("deckproof", help="check every number in a .pptx deck")
    deck.add_argument("deck")
    deck.add_argument("--run", dest="run_id", help="also check numbers against this run")
    deck.add_argument("--sources", help="CSV of metric, year, value, unit to check against")
    stake = sub.add_parser("stake", help="value at stake: cost, working capital and margin")
    stake.add_argument("run_id")
    base = sub.add_parser("baseline", help="fair baseline for a pay-for-results deal")
    base.add_argument("ticker")
    base.add_argument("--set", dest="peer_set")
    base.add_argument("--peers", nargs="*")
    base.add_argument("--base", help="base date, YYYY-MM-DD (default: three years back)")
    meet = sub.add_parser("meeting-brief", help="one checked page before a first meeting")
    meet.add_argument("ticker")
    meet.add_argument("--set", dest="peer_set")
    meet.add_argument("--peers", nargs="*")
    meet.add_argument("--run", dest="run_id")
    meet.add_argument("--out", default="meeting_brief.md")
    scan = sub.add_parser("scan", help="scan annual reports across a set of companies")
    scan.add_argument(
        "kind",
        help="ai_index, ai_governance, tariffs, headcount, or a scanner "
        "an expert added to method/scanners.md",
    )
    scan.add_argument("--set", dest="peer_set")
    scan.add_argument("--tickers", nargs="*")
    scan.add_argument("--run", dest="run_id")
    scan.add_argument("--out", help="also write the full result as JSON")
    ask = sub.add_parser("ask", help="benchmark analyst: one metric across companies")
    ask.add_argument(
        "metric", help="a taxonomy key: revenue, sm, rd, ga, sga, cost_of_revenue, ..."
    )
    ask.add_argument("--year", type=int, required=True, help="calendar year, such as 2025")
    ask.add_argument("--set", dest="peer_set")
    ask.add_argument("--tickers", nargs="*")
    ask.add_argument("--min-revenue", type=float, help="every filer above this revenue, in $")
    ask.add_argument("--dollars", action="store_true", help="the amount, not a share of revenue")
    ask.add_argument("--highlight", nargs="*", help="tickers to color in the chart")
    ask.add_argument("--chart", default="chart.svg")
    atlas = sub.add_parser("atlas", help="restructuring atlas across peer sets")
    atlas.add_argument("--sets", nargs="*", help="peer sets (default: all)")
    atlas.add_argument("--years", type=int, default=6)
    atlas.add_argument("--out", default="atlas.json")
    assure = sub.add_parser("value", help="Value Assurance: forecast, flags, weekly update")
    assure.add_argument("tracker", help="initiatives CSV")
    assure.add_argument("actuals", help="monthly savings CSV")
    assure.add_argument("--company", required=True)
    assure.add_argument("--made-up", action="store_true", help="the data is invented")
    assure.add_argument("--as-of", help="YYYY-MM-DD (default: today)")
    assure.add_argument("--out", default="weekly_update.md")
    intake = sub.add_parser("intake", help="check a client data extract before analysis")
    intake.add_argument("trial_balance", help="CSV: account_id, account_name, amount_usd")
    intake.add_argument("reported", help="CSV: line, amount_usd")
    intake.add_argument("--made-up", action="store_true", help="the data is invented")
    levers = sub.add_parser("levers", help="AI savings map by function, from expert assumptions")
    levers.add_argument("run_id")
    levers.add_argument("--assumptions", help="assumptions table (default: method/levers.md)")
    case = sub.add_parser("case", help="practice case from a run, with checked answers")
    case_sub = case.add_subparsers(dest="case_command", required=True)
    case_new = case_sub.add_parser("new")
    case_new.add_argument("run_id")
    case_new.add_argument("--seed", type=int, default=7)
    case_check = case_sub.add_parser("check")
    case_check.add_argument("case_id")
    case_check.add_argument("answers", nargs="+")
    gate = sub.add_parser("gate", help="quality gate: every tool against known answers")
    gate.add_argument("--repo", help="repo folder with gate/gold.json (default: this one)")
    graph = sub.add_parser("graph", help="what the toolkit knows about a company, linked")
    graph.add_argument("ticker", nargs="?")
    make = sub.add_parser("new-scanner", help="factory: turn a plain-words method into a scanner")
    make.add_argument("name", help="lowercase name, such as esg_climate")
    make.add_argument("--title", required=True, help="what it compares, in plain words")
    make.add_argument(
        "--topic",
        action="append",
        required=True,
        help='"topic_name: word, word, word" (repeat for each topic)',
    )
    make.add_argument("--repo", default=".", help="the Day-One repo folder")
    sub.add_parser("check-method", help="list anything in the method files a tool can't use")
    tree = sub.add_parser("issue-tree", help="check an issue tree and lay out the work plan")
    tree.add_argument("file", help="Markdown: # question, then nested bullets")
    guide = sub.add_parser("interview-guide", help="interview guide from hypotheses")
    guide.add_argument("hypotheses", help="text file, one hypothesis per line")
    synth = sub.add_parser("check-synthesis", help="check an interview synthesis against notes")
    synth.add_argument("draft")
    synth.add_argument("hypotheses")
    synth.add_argument("notes", nargs="+")
    scout = sub.add_parser("tenders", help="public-sector tenders that fit the offer")
    scout.add_argument("--file", help="a saved SAM.gov opportunities response")
    scout.add_argument("--live", action="store_true", help="search SAM.gov (needs SAM_API_KEY)")
    scout.add_argument("--days", type=int, default=14)
    scout.add_argument("--as-of", help="YYYY-MM-DD (default: today)")
    kick = sub.add_parser("kickoff", help="Day-Zero kickoff pack for a new case")
    kick.add_argument("ticker")
    kick.add_argument(
        "--case", dest="case_type", required=True, choices=["cost", "growth", "pricing", "mna"]
    )
    kick.add_argument("--set", dest="peer_set")
    kick.add_argument("--peers", nargs="*")
    kick.add_argument("--run", dest="run_id")
    kick.add_argument("--out", default="kickoff.md")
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
        facts = run_facts(result)  # same order as crosscheck, so a seed picks the same rows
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
    if args.command == "crosscheck":
        return _crosscheck(app, args)
    if args.command == "robustness":
        _print_robustness(app.peer_robustness(args.run_id))
        return 0
    if args.command == "radar":
        _print_radar(app.cost_actions(args.run_id, args.years))
        return 0
    if args.command == "search":
        report = app.search_filings(
            args.phrase, args.tickers, args.forms, args.years, args.run_id, args.limit
        )
        _print_search(report)
        return 0
    if args.command == "watch":
        report = app.turning_points(args.tickers, args.peer_set, args.run_id, args.days)
        Path(args.out).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        _print_watch(report)
        print(f"\nWrote {args.out}. Study {report['study_id']} saved for checking briefs.")
        return 0
    if args.command == "proof":
        report = app.promise_vs_proof(
            args.tickers, args.peer_set, args.run_id, args.years, args.kind
        )
        _write_proof_csv(report, args.out)
        _print_proof(report)
        print(f"\nWrote {args.out}. Study {report['study_id']} saved.")
        return 0
    if args.command == "kickoff":
        made = app.kickoff_pack(args.ticker, args.case_type, args.peers, args.peer_set, args.run_id)
        Path(args.out).write_text(made["page"], encoding="utf-8")
        print(made["page"])
        checked = made["checked"]
        print(
            f"Checked {checked['checked']['numbers']} numbers and {checked['checked']['quotes']} "
            f"quotes: {'passed' if checked['passed'] else checked['problems']}"
        )
        print(f"Wrote {args.out}. Study {made['study_id']} saved.")
        return 0 if checked["passed"] else 1
    if args.command == "tenders":
        found = app.public_sector_scout(args.file, args.live, args.days, args.as_of)
        if found["made_up"]:
            print(f"{found['label']}\n")
        for fit in found["fits"]:
            print(f"fit {fit['fit']}  {fit['title']}")
            print(
                f"       {fit['agency']}, {fit['type']}, due {fit['deadline']} "
                f"({fit['days_left']} days)"
            )
            for item in fit["checklist"]:
                print(f"       [ ] {item}")
        print()
        for skip in found["skipped"]:
            print(f"skipped: {skip['title']} ({skip['reason']})")
        return 0
    if args.command == "issue-tree":
        result = app.check_issue_tree(Path(args.file).read_text(encoding="utf-8"))
        print(f"{result['question']}\n")
        print(f"{'#':>2}  {'Week':<5} {'Question':<44} Analysis")
        for row in result["plan"]:
            print(f"{row['n']:>2}  {row['week']:<5} {row['question'][:44]:<44} {row['analysis']}")
        print("\nData requests:")
        for request in result["data_requests"]:
            print(f"  {request['request']} (leaves {', '.join(map(str, request['for_leaves']))})")
        print()
        for problem in result["problems"]:
            print(f"{problem['severity']:<8} {problem['check']:<12} {problem['detail']}")
        print("\nReady to staff." if result["ready"] else "\nFix the blockers first.")
        return 0 if result["ready"] else 1
    if args.command == "interview-guide":
        lines = [x.strip() for x in Path(args.hypotheses).read_text(encoding="utf-8").splitlines()]
        print(app.interview_guide([x for x in lines if x])["guide"])
        return 0
    if args.command == "check-synthesis":
        lines = [x.strip() for x in Path(args.hypotheses).read_text(encoding="utf-8").splitlines()]
        result = app.check_synthesis(
            args.notes, Path(args.draft).read_text(encoding="utf-8"), [x for x in lines if x]
        )
        print(json.dumps(result, indent=2))
        return 0 if result["passed"] else 1
    if args.command == "new-scanner":
        pairs = []
        for raw in args.topic:
            topic, _, words = raw.partition(":")
            pairs.append((topic.strip(), words.strip()))
        for path in factory.new_scanner(Path(args.repo), args.name, args.title, pairs):
            print(f"wrote {path}")
        print(f"\nRun it: dayone scan {args.name} --set software")
        print(f"Test it: uv run pytest tests/test_scanner_{args.name}.py")
        return 0
    if args.command == "check-method":
        result = app.check_method()
        for problem in result["problems"]:
            print(f"problem: {problem}")
        print(
            f"{result['files']} method files checked: "
            f"{'all usable' if result['ok'] else 'fix the problems above'}"
        )
        return 0 if result["ok"] else 1
    if args.command == "graph":
        found = app.company_graph(args.ticker)
        if not args.ticker:
            print(json.dumps(found, indent=2))
            return 0
        company = found["company"]
        print(f"{company.get('name', '')} ({args.ticker.upper()})")
        print(f"Peers: {', '.join(p['id'].split(':')[1] for p in found['peers']) or 'none'}")
        for event in found["events"][:6]:
            print(f"  event   {event['filed']}  {event['signal']}")
        for program in found["programs"][:6]:
            print(
                f"  program {program['filed']}  {program['source'][:30]:<30} {program['verdict']}"
            )
        for scan in found["scans"]:
            print(f"  scan    {scan['scanner']:<14} rank {scan['rank']} of {scan['of']}")
        print(f"{len(found['metrics'])} metrics and {len(found['filings'])} source filings linked.")
        return 0
    if args.command == "gate":
        result = app.quality_gate(args.repo)
        for row in result["cases"]:
            print(f"{'pass' if row['passed'] else 'FAIL'}  {row['name']:<34} {row['detail']}")
        classifier = result["classifier"]
        print(
            f"\nLeadership classifier: precision {classifier['precision']:.0%}, recall "
            f"{classifier['recall']:.0%} on {classifier['cases']} sentences"
        )
        print(f"Gate: {result['score']} of {result['of']} passed")
        return 0 if result["passed"] else 1
    if args.command == "case":
        if args.case_command == "new":
            made = app.new_case(args.run_id, args.seed)
            print("\n".join(made["facts"]) + "\n")
            for question in made["questions"]:
                print(f"{question['id']}. {question['ask']}")
            print(f'\nAnswer with: dayone case check {made["case_id"]} "<q1>" "<q2>" ...')
            return 0
        graded = app.check_case(args.case_id, args.answers)
        for row in graded["graded"]:
            mark = "right" if row["correct"] else f"not quite: {row['answer']}"
            print(f"{row['id']}. {row['given']}: {mark}")
        print(f"\nScore: {graded['score']} of {graded['of']}")
        return 0
    if args.command == "levers":
        found = app.ai_savings_map(args.run_id, args.assumptions)
        if found["made_up_assumptions"]:
            print(f"{found['assumptions_label']}\n")
        for row in found["functions"]:
            low, high = row["saving_low_usd"] / 1e6, row["saving_high_usd"] / 1e6
            print(f"{row['function']:<34} {row['line']:<16} ${low:>8,.0f}M to ${high:>8,.0f}M")
        totals = found["totals"]
        low, high = totals["saving_low_usd"] / 1e6, totals["saving_high_usd"] / 1e6
        print(
            f"\nTotal ${low:,.0f}M to ${high:,.0f}M ({totals['saving_low_pct']:.1%} to "
            f"{totals['saving_high_pct']:.1%} of revenue)"
        )
        for skip in found["skipped"]:
            print(f"skipped: {skip['function']} ({skip['reason']})")
        for note in found["notes"]:
            print(f"note: {note}")
        return 0
    if args.command == "intake":
        checked = app.check_intake(args.trial_balance, args.reported, args.made_up)
        if checked["made_up_data"]:
            print("Made-up data for a fictional company.\n")
        print(f"{checked['accounts']} accounts mapped by the rules in method/intake.md\n")
        for line, tie in checked["ties"].items():
            mark = "ties" if tie["ties"] else f"gap {tie['gap_usd']:+,.0f}"
            print(
                f"  {line:<17} reported {tie['reported_usd']:>15,.0f}  mapped "
                f"{tie['mapped_usd']:>15,.0f}  {mark}"
            )
        print()
        for problem in checked["problems"]:
            print(f"{problem['severity']:<8} {problem['check']:<10} {problem['detail']}")
            if problem.get("suspects"):
                print(f"{'':<19} look at: {'; '.join(problem['suspects'])}")
        print("\nReady for analysis." if checked["ready"] else "\nNot ready: fix the blockers.")
        return 0 if checked["ready"] else 1
    if args.command == "value":
        made = app.value_assurance(
            args.tracker, args.actuals, args.company, args.made_up, args.as_of
        )
        Path(args.out).write_text(made["page"], encoding="utf-8")
        print(made["page"])
        checked = made["checked"]
        print(
            f"Checked {checked['checked']['numbers']} numbers: "
            f"{'passed' if checked['passed'] else checked['problems']}"
        )
        print(f"Wrote {args.out}. Study {made['study_id']} saved.")
        return 0 if checked["passed"] else 1
    if args.command == "atlas":
        report = app.restructuring_atlas(args.sets, args.years)
        Path(args.out).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        _print_atlas(report)
        print(f"\nWrote {args.out}. Study {report['study_id']} saved.")
        return 0
    if args.command == "ask":
        report = app.benchmark_question(
            args.metric,
            args.year,
            args.tickers,
            args.peer_set,
            args.min_revenue,
            not args.dollars,
            args.highlight,
        )
        shutil.copyfile(report["chart_svg_path"], args.chart)
        key, pct = report["measure"], report["per_revenue"]
        print(f"{report['question']} ({report['stats']['n']} companies)\n")
        for row in report["companies"][:25]:
            value = f"{row[key]:.1%}" if pct else f"${row[key] / 1e9:,.2f}B"
            print(f"{row['rank']:>3}  {row['ticker'] or '-':<6} {row['name'][:34]:<34} {value:>9}")
        stats = report["stats"]
        suffix = "pct" if pct else "usd"
        if f"median_{suffix}" in stats:
            show = (lambda v: f"{v:.1%}") if pct else (lambda v: f"${v / 1e9:,.2f}B")
            print(
                f"\nMedian {show(stats[f'median_{suffix}'])}, middle half "
                f"{show(stats[f'p25_{suffix}'])} to {show(stats[f'p75_{suffix}'])}"
            )
        if report["missing"]:
            print(f"Not tagged the same way: {', '.join(report['missing'])}")
        print(f"Chart: {args.chart}. Study {report['study_id']} saved.")
        return 0
    if args.command == "scan":
        report = app.scan_filings(args.kind, args.tickers, args.peer_set, args.run_id)
        if args.out:
            Path(args.out).write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        _print_scan(report)
        print(f"\nStudy {report['study_id']} saved.")
        return 0
    if args.command == "meeting-brief":
        made = app.meeting_brief(args.ticker, args.peers, args.peer_set, args.run_id)
        Path(args.out).write_text(made["page"], encoding="utf-8")
        print(made["page"])
        checked = made["checked"]
        print(
            f"Checked {checked['checked']['numbers']} numbers and {checked['checked']['quotes']} "
            f"quotes: {'passed' if checked['passed'] else checked['problems']}"
        )
        print(f"Wrote {args.out}. Study {made['study_id']} saved.")
        return 0 if checked["passed"] else 1
    if args.command == "baseline":
        _print_baseline(app.fair_baseline(args.ticker, args.peers, args.peer_set, args.base))
        return 0
    if args.command == "stake":
        _print_stake(app.value_at_stake(args.run_id))
        return 0
    if args.command == "deckproof":
        checked = app.check_deck(args.deck, args.run_id, args.sources)
        print(
            f"{checked['deck']}: {checked['slides']} slides, {checked['numbers_checked']} "
            f"numbers, {checked['errors']} errors, {checked['warnings']} warnings\n"
        )
        for problem in checked["problems"]:
            where = f"slide {problem['slide']}" if problem["slide"] else "deck"
            text = f" [{problem['text']}]" if problem["text"] else ""
            print(
                f"{where:<9} {problem['severity']:<8} {problem['check']:<12} "
                f"{problem['detail']}{text}"
            )
        print("\nPassed." if checked["passed"] else "\nFix the errors before it goes out.")
        return 0 if checked["passed"] else 1
    if args.command == "verify-brief":
        if not Path(args.file).is_file():
            print(f"No such file: {args.file}", file=sys.stderr)
            return 2
        draft = Path(args.file).read_text(encoding="utf-8")
        checked = app.verify_brief(args.study_id, draft, args.kind)
        print(json.dumps(checked, indent=2))
        return 0 if checked["passed"] else 1
    return 2


def _print_atlas(report: dict[str, Any]) -> None:
    def pct(row: dict[str, Any], key: str) -> str:
        return f"{row[key]:.0%}" if key in row else "-"

    def line(name: str, row: dict[str, Any]) -> str:
        nxt = row.get("median_next_vs_peers_pts")
        return (
            f"{name:<12} {row['programs']:>8} {row['two_years']:>9} "
            f"{pct(row, 'kept_costs_down_pct'):>10} {pct(row, 'held_pct'):>6} "
            f"{row['one_year']:>9} {pct(row, 'early_gain_pct'):>11} "
            f"{'-' if nxt is None else f'{nxt:+.1f}':>12}"
        )

    print(
        f"{'Sector':<12} {'Programs':>8} {'Two years':>9} {'Kept down':>10} {'Held':>6} "
        f"{'One year':>9} {'Early gain':>11} {'Next yr pts':>12}"
    )
    for name, row in report["sectors"].items():
        print(line(name, row))
    print(line("all", report["overall"]))
    print("\nBy year announced:")
    for year, row in report["by_year"].items():
        print(line(year, row))
    print(f"\n{report['note']}")


def _print_scan(report: dict[str, Any]) -> None:
    kind = report["scanner"]
    for c in report["companies"]:
        if kind == "ai_index":
            rd = c["rd_share_change_pts"]
            print(
                f"{c['index']:>5.1f}  {c['ticker']:<5} AI words per 10k "
                f"{c['ai_per_10k_words']:>5.1f}, agent mentions {c['agent_hits']:>3}, R&D share "
                f"{'n/a' if rd is None else f'{rd:+.1f} pts'}"
            )
        elif kind == "ai_governance":
            print(
                f"{c['covered_count']}/{len(report['topics'])}  {c['ticker']:<5} missing: "
                f"{', '.join(c['missing']) or 'none'}"
            )
        elif kind == "tariffs":
            print(
                f"{c['score']:>5.1f}  {c['ticker']:<5} tariff words per 10k "
                f"{c['tariff_per_10k_words']:>5.1f}, with numbers {c['quantified_sentences']:>2}, "
                f"countries: {', '.join(c['countries']) or 'none'}"
            )
        elif kind != "headcount":
            covered = [t for t, v in c["topics"].items() if v["covered"]]
            print(
                f"{c['covered_count']}/{len(report['topics'])}  {c['ticker']:<5} hits per 10k "
                f"{c['hits_per_10k_words']:>5.1f}, covers: {', '.join(covered) or 'none'}"
            )
        else:
            change = c.get("employee_change_pct")
            print(
                f"{c['ticker']:<5} {c['employees']:>11,.0f} employees "
                f"({'n/a' if change is None else f'{change:+.1%}'}), revenue per employee "
                f"${(c.get('revenue_per_employee_usd') or 0) / 1e3:,.0f}K, "
                f"announced cuts: {len(c['workforce_cuts'])}"
            )
    print(f"\n{report['note']}")


def _print_baseline(report: dict[str, Any]) -> None:
    def usd(value: float) -> str:
        return f"${value / 1e6:,.0f}M"

    print(
        f"{report['name']} ({report['target']}): base year to {report['base_end']}, core cost "
        f"{report['base_core_pct']:.1%} of revenue\n"
    )
    print(
        f"{'Year to':<11} {'Core':>6} {'Peers':>7} {'Fair base':>9} {'Naive saving':>13} "
        f"{'Fair saving':>12}"
    )
    for y in report["years"]:
        print(
            f"{y['end']:<11} {y['target_core_pct']:>6.1%} {y['peer_change_used_pts']:>+6.1f}p "
            f"{y['adjusted_baseline_pct']:>9.1%} {usd(y['naive_saving_usd']):>13} "
            f"{usd(y['fair_saving_usd']):>12}"
        )
        for flag in y["flags"]:
            print(f"{'':<11} note: {flag}")
    totals = report["totals"]
    print(
        f"\nTotal: naive {usd(totals['naive_saving_usd'])}, fair {usd(totals['fair_saving_usd'])}"
        f", difference {usd(totals['difference_usd'])}"
    )
    print(f"Study {report['study_id']} saved.")


def _print_stake(report: dict[str, Any]) -> None:
    def usd(value: float) -> str:
        return f"${value / 1e9:,.2f}B" if abs(value) >= 1e9 else f"${value / 1e6:,.0f}M"

    cost, wc, margin = report["cost"], report["working_capital"], report["margin"]
    print(f"{report['target']}, fiscal year to {report['fiscal_year_end']}\n")
    print(f"Cost (a year):           {usd(cost['conservative_usd'])} to {usd(cost['stretch_usd'])}")
    print(
        f"Working capital (once):  {usd(wc['cash_release_conservative_usd'])} to "
        f"{usd(wc['cash_release_stretch_usd'])}"
    )
    for metric, entry in wc["levers"].items():
        if "target_days" in entry:
            print(
                f"  {metric.upper()}: {entry['target_days']:.1f} days against a median of "
                f"{entry['median_days']:.1f} ({entry['basis']})"
            )
        else:
            print(f"  {metric.upper()}: {entry.get('note', '')}")
    if margin:
        print(
            f"Margin (context):        {margin['target_pct']:.1%} against a median of "
            f"{margin['median_pct']:.1%}"
        )
    for note in report["notes"]:
        print(f"note: {note}")
    print("\nThe three views are never added together.")


def _print_watch(report: dict[str, Any]) -> None:
    print(f"Turning points from {report['since']} to {report['until']}, strongest first:\n")
    for company in report["companies"]:
        print(f"{company['score']:>4.0f}  {company['ticker']:<5} {company['name']}")
        for signal in company["signals"][:4]:
            quote = f': "{signal["quote"][:110]}"' if signal.get("quote") else ""
            print(f"        {signal['filed']}  {signal['signal']}{quote}")
        gap = company["metrics"].get("core_cost_gap_pts")
        if gap is not None:
            print(f"        core cost {gap:+.1f} pts against the others' median")
    for note in report.get("notes", []):
        print(f"note: {note}")


PROOF_COLUMNS = (
    "ticker",
    "filed",
    "source",
    "workforce",
    "charges",
    "base_end",
    "base_core_pct",
    "next_end",
    "next_vs_peers_pts",
    "latest_end",
    "latest_vs_peers_pts",
    "verdict",
    "reshuffle_quote",
    "url",
)


def _proof_row(program: dict[str, Any]) -> dict[str, Any]:
    nxt, last = program.get("next") or {}, program.get("latest") or {}
    headline = program.get("headline", {})
    return {
        "ticker": program["ticker"],
        "filed": program["filed"],
        "source": program.get("source", ""),
        "workforce": headline.get("workforce", ""),
        "charges": headline.get("charges", "")
        or (f"{program['charges_pct']:.1%} of revenue" if program.get("charges_pct") else ""),
        "base_end": program.get("base_end") or "",
        "base_core_pct": f"{program['base_core_pct']:.3f}" if program.get("base_core_pct") else "",
        "next_end": nxt.get("end", ""),
        "next_vs_peers_pts": f"{nxt['vs_peers_pts']:.1f}" if nxt else "",
        "latest_end": last.get("end", ""),
        "latest_vs_peers_pts": f"{last['vs_peers_pts']:.1f}" if last else "",
        "verdict": program["verdict"],
        "reshuffle_quote": program.get("reshuffle_quote", ""),
        "url": program.get("url", ""),
    }


def _write_proof_csv(report: dict[str, Any], out: str) -> None:
    with open(out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=PROOF_COLUMNS)
        writer.writeheader()
        for program in report["programs"]:
            writer.writerow(_proof_row(program))


def _print_proof(report: dict[str, Any]) -> None:
    print(f"Programs from {report['since']} to {report['until']}, newest first:\n")
    for program in report["programs"]:
        row = _proof_row(program)
        against = row["latest_vs_peers_pts"] or row["next_vs_peers_pts"]
        against = f"{against} pts against peers" if against else ""
        what = row["workforce"] or row["charges"] or program.get("source", "")
        overlap = program.get("overlaps_cost_program")
        note = f"  (cost program {', '.join(overlap)} too)" if overlap else ""
        print(
            f"{row['filed']}  {row['ticker']:<5} {what[:28]:<28} "
            f"{row['verdict']:<18} {against}{note}"
        )
    summary = report["summary"]
    print(f"\nJudged {summary['judged']} of {summary['programs']}: {summary['counts']}")
    print(f"Repeat restructurers: {', '.join(summary['repeat_companies']) or 'none'}")


CROSSCHECK_COLUMNS = {
    "company": "company",
    "line": "line",
    "period_end": "period_end",
    "xbrl_tag": "xbrl_tag",
    "value_usd": "value_usd",
    "status": "status",
    "shown": "shown_in_10k",
    "scale": "scale",
    "label": "row_label",
    "accession": "accession",
    "viewer": "open_in_viewer",
    "document": "document",
    "detail": "detail",
}


def _crosscheck(app: DayOne, args: argparse.Namespace) -> int:
    report = app.crosscheck(args.run_id, args.n, args.seed)
    with open(args.out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CROSSCHECK_COLUMNS.values())
        for row in report["rows"]:
            values = {**row, "value_usd": f"{row['value_usd']:.0f}"}
            writer.writerow([values.get(key, "") for key in CROSSCHECK_COLUMNS])
    counts = ", ".join(f"{n} {status}" for status, n in sorted(report["counts"].items()))
    print(f"Checked {report['checked']} numbers in {report['documents']} filed 10-Ks: {counts}")
    for row in report["rows"]:
        if row["status"] != "match":
            print(f"  {row['status']}: {row['company']} {row['line']} {row['period_end']}")
    print(f"Wrote {args.out}. Spot-check a few rows by eye with the viewer links.")
    return 0 if report["counts"].get("match", 0) == report["checked"] else 1


def _print_robustness(report: dict[str, Any]) -> None:
    print("Leave one peer out: drop each peer in turn and redo the median gap.\n")
    for line in report["lines"].values():
        side = "same side of the median" if line["same_side_every_time"] else "CHANGES SIDE"
        text = (
            f"{line['bucket']}: gap {line['gap_pts']:.1f} pts; dropping one peer gives "
            f"{line['low_gap_pts']:.1f} to {line['high_gap_pts']:.1f} pts ({side}); "
            f"biggest move when dropping "
            f"{', '.join(line['biggest_move_when_dropping']) or 'any (none moves it)'}"
        )
        if line["sized"] and line["gap_pts"] > 0:
            text += (
                f"; conservative ${line['low_conservative_usd'] / 1e9:.2f}B to "
                f"${line['high_conservative_usd'] / 1e9:.2f}B"
            )
        if line["fragile"]:
            text += " [fragile: fewer than the minimum peers after dropping one]"
        print(text)


def _print_radar(report: dict[str, Any]) -> None:
    print(f"8-K Item 2.05 filings from {report['since']} to {report['until']}:\n")
    for action in report["actions"]:
        facts = "; ".join(f"{k} {v}" for k, v in action["headline"].items()) or "see quotes"
        print(f"{action['filed']} {action['ticker']} {action['form']}: {facts}")
        print(f"  {action['url']}")
        for quote in action["quotes"][:2]:
            print(f'  "{quote}"')
    if not report["actions"]:
        print("None found.")
    print(f"\nNo Item 2.05 filing: {', '.join(report['companies_without']) or 'none'}")
    print(report["note"])


def _print_search(report: dict[str, Any]) -> None:
    print(
        f'"{report["phrase"]}" in {", ".join(report["forms"])} from {report["since"]} to '
        f"{report['until']}: {report['total_hits']} filings, showing {report['shown']}.\n"
    )
    for hit in report["hits"]:
        print(f"{hit['filed']} {hit['ticker'] or hit['company']} {hit['form']}: {hit['url']}")
        for quote in hit["quotes"]:
            print(f'  "{quote}"')


if __name__ == "__main__":
    sys.exit(main())
