"""Orchestration shared by the MCP server and the command line."""

from __future__ import annotations

import json
import re
import statistics
import threading
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from . import __version__, annual, casesim, factory, scanners
from . import atlas as atlas_mod
from . import baseline as baseline_mod
from . import frames as frames_mod
from . import gate as gate_mod
from . import graph as graph_mod
from . import intake as intake_mod
from . import kickoff as kickoff_mod
from . import levers as levers_mod
from . import meeting as meeting_mod
from . import plan as plan_mod
from . import proof as proof_mod
from . import radar as radar_mod
from . import stake as stake_mod
from . import tenders as tenders_mod
from . import value as value_mod
from .crosscheck import crosscheck
from .deckproof import check_deck, load_sources
from .engine import (
    ENGINE_VERSION,
    CompanyData,
    DataError,
    benchmark,
    build_company,
    leave_one_out,
)
from .evidence import company_evidence
from .method import Method, load_method
from .report import utc_now, write_reports
from .search import cost_actions, search_filings
from .sec import SecClient, default_data_dir
from .store import (
    load_evidence,
    load_extra,
    load_run,
    load_study,
    make_run_id,
    run_dir,
    save_evidence,
    save_extra,
    save_filing_text,
    save_run,
    save_study,
)
from .verify import check_draft, label_problems

FINANCIAL_SIC = range(6000, 6800)  # finance, insurance and real estate
MAX_PEERS, MAX_YEARS, MAX_DRAFT_CHARS = 12, 5, 60_000
PROMISE_KINDS = ("cost", "ai", "synergy")
METHOD_DIR = Path(__file__).resolve().parent.parent / "method"
SCAN_KINDS = ("ai_index", "ai_governance", "tariffs", "headcount")
MAX_STUDY_COMPANIES = 30  # a radar watch or a study covers at most this many companies
COST_LINES = ("cost_of_revenue", "sm", "ga", "sga", "rd", "other_opex")
EXTRAS = (
    "crosscheck",
    "robustness",
    "cost_actions",
    "stake",
    "baseline",
)  # add-on results saved with a run
LABELS = {
    "cost_of_revenue_pct": "Cost of revenue",
    "gross_margin_pct": "Gross margin",
    "sm_pct": "Sales and marketing",
    "ga_pct": "General and administrative",
    "sga_pct": "SG&A (sales, general and administrative)",
    "rd_pct": "Research and development",
    "other_opex_pct": "Other operating items",
    "opex_pct": "Total operating expenses",
    "operating_margin_pct": "Operating margin",
    "sbc_pct": "Stock-based compensation (memo)",
}


class OutOfScope(ValueError):
    """The company can't be benchmarked on these ratios; the message says why."""


class DayOne:
    def __init__(
        self, sec: SecClient | None = None, method: Method | None = None, root: Path | None = None
    ) -> None:
        self._sec = sec
        self.method = method or load_method()
        self.root = root or default_data_dir()
        self._runs = threading.Semaphore(2)  # fair use on a shared server

    @property
    def sec(self) -> SecClient:
        """The SEC client, made on first use, so tools that read only local files (Value
        Assurance, the intake checker, Deck Proof without a run) don't need EDGAR_IDENTITY."""
        if self._sec is None:
            self._sec = SecClient()
        return self._sec

    @sec.setter
    def sec(self, client: SecClient) -> None:
        self._sec = client

    # -- companies --------------------------------------------------------------
    def resolve(self, query: str) -> dict[str, Any]:
        tickers = self.sec.tickers()
        q = query.strip().upper()
        if q in tickers:
            ticker, info = q, tickers[q]
        else:
            low = query.strip().lower()
            matches = [(t, v) for t, v in tickers.items() if v["title"].lower() == low] or [
                (t, v) for t, v in tickers.items() if low in v["title"].lower()
            ]
            by_cik: dict[int, tuple[str, dict[str, Any]]] = {}
            for t, v in matches:
                by_cik.setdefault(v["cik"], (t, v))
            if not by_cik:
                raise ValueError(f"no SEC registrant matches {query!r}")
            if len(by_cik) > 1:
                return {
                    "ambiguous": True,
                    "candidates": [
                        {"ticker": t, "name": v["title"]} for t, v in list(by_cik.values())[:8]
                    ],
                    "next": "Ask the user which company they mean.",
                }
            ticker, info = next(iter(by_cik.values()))
        cik = info["cik"]
        submissions = self.sec.submissions(cik)
        sic = int(submissions.get("sic") or 0)
        facts = self.sec.companyfacts(cik)
        forms = set(submissions["filings"]["recent"]["form"])
        reason = ""
        if sic in FINANCIAL_SIC:
            reason = (
                f"{submissions['name']} is a financial, insurance or real estate company "
                f"(SIC {sic}, {submissions.get('sicDescription')}). Its P&L runs on "
                "interest, claims or property income, so these cost ratios don't compare."
            )
        elif "us-gaap" not in facts.get("facts", {}):
            reason = "It reports under IFRS, and the taxonomy maps US GAAP tags only."
        elif "10-K" not in forms:
            reason = "It doesn't file 10-K annual reports (for example, a foreign private issuer)."
        return {
            "ticker": ticker,
            "cik": cik,
            "name": submissions["name"],
            "sic": sic,
            "industry": submissions.get("sicDescription"),
            "fiscal_year_end": submissions.get("fiscalYearEnd"),
            "in_scope": not reason,
            "reason": reason,
        }

    def propose_peers(self, ticker: str) -> dict[str, Any]:
        company = self.resolve(ticker)
        if company.get("ambiguous"):
            return company
        confirm = "Show these to the user and ask them to confirm or edit before benchmarking."
        for name, members in self.method.peer_sets.items():
            if company["ticker"] in members:
                return {
                    "peer_set": name,
                    "peers": [m for m in members if m != company["ticker"]],
                    "reason": f"{company['ticker']} is in the curated '{name}' set "
                    "(method/peers.md)",
                    "next": confirm,
                }
        tickers = self.sec.tickers()
        for name, members in self.method.peer_sets.items():
            sics = {
                int(self.sec.submissions(tickers[m]["cik"]).get("sic") or 0)
                for m in members
                if m in tickers
            }
            if company["sic"] in sics:
                return {
                    "peer_set": name,
                    "peers": members,
                    "reason": f"same industry code (SIC {company['sic']}) as members of the "
                    f"curated '{name}' set",
                    "next": confirm,
                }
        return {
            "peer_set": None,
            "peers": [],
            "reason": "No curated peer set covers this industry yet.",
            "next": "Ask the user for 5 to 10 peers.",
        }

    def _company(self, info: dict[str, Any], years: int, as_of: date | None) -> CompanyData:
        facts = self.sec.companyfacts(info["cik"])
        return build_company(
            facts, info["ticker"], info["cik"], info["name"], self.method, years, as_of
        )

    # -- benchmark --------------------------------------------------------------
    def run_benchmark(
        self,
        target: str,
        peers: list[str],
        years: int = 3,
        shares: dict[str, float] | None = None,
        as_of: date | None = None,
    ) -> dict[str, Any]:
        if not 1 <= years <= MAX_YEARS:
            raise ValueError(f"years must be between 1 and {MAX_YEARS}")
        for key, share in (shares or {}).items():
            if key not in self.method.sizing or not 0 <= share <= 1:
                raise ValueError(f"addressable share for {key!r} must be a known line, 0 to 1")
        info = self.resolve(target)
        if info.get("ambiguous"):
            raise ValueError(f"{target!r} is ambiguous; resolve the company first")
        if not info["in_scope"]:
            raise OutOfScope(info["reason"])
        wanted = list(dict.fromkeys(p.strip().upper() for p in peers if p.strip()))
        wanted = [p for p in wanted if p != info["ticker"]]
        if not 2 <= len(wanted) <= MAX_PEERS:
            raise ValueError(f"give 2 to {MAX_PEERS} peers")

        with self._runs:
            started, requests_before = time.perf_counter(), self.sec.requests_made
            target_data = self._company(info, years, as_of)
            peer_data: list[CompanyData] = []
            skipped: list[dict[str, str]] = []
            for ticker in wanted:
                try:
                    peer = self.resolve(ticker)
                    if peer.get("ambiguous") or not peer["in_scope"]:
                        skipped.append(
                            {
                                "type": "skipped_peer",
                                "ticker": ticker,
                                "detail": peer.get("reason") or "ambiguous ticker",
                            }
                        )
                        continue
                    peer_data.append(self._company(peer, years + 1, as_of))
                except (ValueError, DataError) as error:
                    skipped.append({"type": "skipped_peer", "ticker": ticker, "detail": str(error)})
            result = benchmark(target_data, peer_data, self.method, shares, years)
            result["flags"] = skipped + result["flags"]
            accessions = sorted(
                {
                    f["accn"]
                    for c in result["companies"].values()
                    for p in c["periods"]
                    for f in p["sources"].values()
                }
            )
            payload = {
                "target": target_data.ticker,
                "peers": sorted(result["peers"]),
                "years": years,
                "shares": {k: v["share"] for k, v in result["sizing"]["lines"].items()},
                "method_version": self.method.version,
                "engine_version": ENGINE_VERSION,
                "as_of": as_of.isoformat() if as_of else None,
                "accessions": accessions,
            }
            run_id = make_run_id(payload)
            result["meta"] = {
                **payload,
                "run_id": run_id,
                "plugin_version": __version__,
                "generated_at": utc_now(),
                "seconds": round(time.perf_counter() - started, 2),
                "sec_requests": self.sec.requests_made - requests_before,
            }
            save_run(result, self.root)
            result["reports"] = self._redraw(result)
            save_run(result, self.root)
            return result

    def _redraw(self, result: dict[str, Any]) -> dict[str, str]:
        """Rewrite report.html and the workbook with all evidence and checks saved so far."""
        run_id = result["meta"]["run_id"]
        evidence, _ = load_evidence(run_id, self.root)
        extras = {name: load_extra(run_id, name, self.root) for name in EXTRAS}
        return write_reports(result, run_dir(run_id, self.root), evidence, extras)

    # -- evidence and verification --------------------------------------------------
    def get_evidence(
        self, run_id: str, ticker: str, lines: list[str] | None = None
    ) -> dict[str, Any]:
        result = load_run(run_id, self.root)
        ticker = ticker.strip().upper()
        if ticker not in result["companies"]:
            raise ValueError(f"{ticker} is not part of run {run_id}")
        if not lines:
            p0 = result["stats"].get("p0", {})
            skip = {"sga"} if result["mode"] == "split" else {"sm", "ga"}
            lines = [
                k
                for k in COST_LINES
                if k not in skip and p0.get(f"{k}_pct", {}).get("gap_pts", 0) > 0
            ]
            lines = lines or ["opex"]
        company = result["companies"][ticker]
        as_of = date.fromisoformat(result["meta"]["as_of"]) if result["meta"]["as_of"] else None
        payload, mda = company_evidence(self.sec, company["cik"], ticker, lines, as_of)
        save_evidence(run_id, ticker, payload, mda, self.root)
        self._redraw(result)
        return payload

    def verify_pack(self, run_id: str, draft: str) -> dict[str, Any]:
        if len(draft) > MAX_DRAFT_CHARS:
            raise ValueError("draft is too long to verify in one call; split it")
        result = load_run(run_id, self.root)
        _, corpus = load_evidence(run_id, self.root)
        extra = self._checkable_extras(run_id)
        report = check_draft(result, draft, corpus, extra)
        report["run_id"] = run_id
        if not corpus:
            report["note"] = "No evidence fetched for this run, so any quotes will fail."
        return report

    def _checkable_extras(self, run_id: str) -> dict[str, Any]:
        """Saved add-on results whose numbers a memo or deck may also state."""
        return {
            name: load_extra(run_id, name, self.root) or {}
            for name in ("robustness", "stake", "baseline")
        }

    # -- value at stake -----------------------------------------------------------------
    def value_at_stake(self, run_id: str) -> dict[str, Any]:
        """Cost, working capital and margin prizes against the run's peers."""
        run = load_run(run_id, self.root)
        facts = {t: self.sec.companyfacts(int(c["cik"])) for t, c in run["companies"].items()}
        report = stake_mod.value_at_stake(run, facts, self.method.texts.get("stake"))
        report["run_id"] = run_id
        save_extra(run_id, "stake", report, self.root)
        return report

    # -- automated checks and searches ---------------------------------------------
    def crosscheck(self, run_id: str, sample: int | None = None, seed: int = 7) -> dict[str, Any]:
        """Find each number of the run in the filed 10-K's own tags (all, or a sample)."""
        if sample is not None and not 1 <= sample <= 1000:
            raise ValueError("sample must be between 1 and 1000")
        result = load_run(run_id, self.root)
        report = crosscheck(self.sec, result, sample, seed)
        save_extra(run_id, "crosscheck", report, self.root)
        self._redraw(result)
        return report

    def peer_robustness(self, run_id: str) -> dict[str, Any]:
        """Drop each peer in turn: does the gap survive, and how much does it move?"""
        min_peers = int(self.method.params.get("min_peers", 5))
        result = load_run(run_id, self.root)
        report = leave_one_out(result, min_peers)
        save_extra(run_id, "robustness", report, self.root)
        self._redraw(result)
        return report

    def _window(self, result: dict[str, Any] | None, years: int) -> tuple[date, date]:
        if not 1 <= years <= MAX_YEARS:
            raise ValueError(f"years must be between 1 and {MAX_YEARS}")
        as_of = (result or {}).get("meta", {}).get("as_of")
        until = date.fromisoformat(as_of) if as_of else date.today()
        return until - timedelta(days=round(365.25 * years)), until

    def cost_actions(self, run_id: str, years: int = 3) -> dict[str, Any]:
        """Restructuring announcements (8-K Item 2.05) by the run's target and peers."""
        result = load_run(run_id, self.root)
        since, until = self._window(result, years)
        companies = {
            ticker: int(result["companies"][ticker]["cik"])
            for ticker in [result["target"], *result["peers"]]
        }
        report, texts = cost_actions(self.sec, companies, since, until)
        for name, text in texts.items():
            save_filing_text(run_id, name, text, self.root)
        report["run_id"] = run_id
        save_extra(run_id, "cost_actions", report, self.root)
        self._redraw(result)
        return report

    def search_filings(
        self,
        phrase: str,
        tickers: list[str] | None = None,
        forms: list[str] | None = None,
        years: int = 3,
        run_id: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Phrase search across filings. With a run ID, searches the run's companies by
        default and keeps the quotes so verify_pack accepts them."""
        if not 1 <= limit <= 25:
            raise ValueError("limit must be between 1 and 25")
        result = load_run(run_id, self.root) if run_id else None
        companies: dict[str, int] = {}
        if tickers:
            known = self.sec.tickers()
            for ticker in tickers[: MAX_PEERS + 1]:
                ticker = ticker.strip().upper()
                if ticker not in known:
                    raise ValueError(f"unknown ticker {ticker!r}; use resolve_company first")
                companies[ticker] = int(known[ticker]["cik"])
        elif result:
            companies = {
                ticker: int(result["companies"][ticker]["cik"])
                for ticker in [result["target"], *result["peers"]]
            }
        since, until = self._window(result, years)
        report, texts = search_filings(
            self.sec, phrase, companies, forms or ["10-K", "10-Q", "8-K"], since, until, limit
        )
        if run_id:
            for name, text in texts.items():
                save_filing_text(run_id, name, text, self.root)
            report["run_id"] = run_id
        return report

    # -- studies across a set of companies ------------------------------------------
    def company_set(
        self,
        tickers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
    ) -> list[str]:
        """The companies to study: given tickers, a named peer set, or a run's companies."""
        if tickers:
            names = [t.strip().upper() for t in tickers if t.strip()]
        elif peer_set:
            if peer_set not in self.method.peer_sets:
                raise ValueError(
                    f"unknown peer set {peer_set!r}; known: {sorted(self.method.peer_sets)}"
                )
            names = list(self.method.peer_sets[peer_set])
        elif run_id:
            result = load_run(run_id, self.root)
            names = [result["target"], *result["peers"]]
        else:
            raise ValueError("give tickers, a peer set or a run ID")
        names = list(dict.fromkeys(names))
        if not 2 <= len(names) <= MAX_STUDY_COMPANIES:
            raise ValueError(f"give 2 to {MAX_STUDY_COMPANIES} companies")
        return names

    def companies(
        self, names: list[str], years: int = 6
    ) -> tuple[dict[str, CompanyData], list[str]]:
        """Build each company's fiscal years; companies whose data can't be read are skipped
        with a note instead of stopping the study."""
        built: dict[str, CompanyData] = {}
        notes: list[str] = []
        known = self.sec.tickers()
        for name in names:
            info = known.get(name)
            if info is None:
                notes.append(f"{name}: unknown ticker, skipped")
                continue
            try:
                built[name] = build_company(
                    self.sec.companyfacts(int(info["cik"])),
                    name,
                    int(info["cik"]),
                    info.get("title", name),
                    self.method,
                    years,
                )
            except (DataError, KeyError) as error:
                notes.append(f"{name}: {error}")
        return built, notes

    def _proof(
        self, built: dict[str, CompanyData], since: date, until: date
    ) -> tuple[dict[str, Any], dict[str, str]]:
        report, texts = cost_actions(self.sec, {t: c.cik for t, c in built.items()}, since, until)
        rules = proof_mod.rules_from(self.method.texts.get("proof"))
        proof = proof_mod.promise_vs_proof(built, report["actions"], texts, rules, since)
        proof["since"], proof["until"] = since.isoformat(), until.isoformat()
        return proof, texts

    def promise_vs_proof(
        self,
        tickers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
        years: int = 4,
        kind: str = "cost",
    ) -> dict[str, Any]:
        """Did each company's promises show up in its numbers, and last? kind "cost": cost
        programs (8-K Item 2.05 or large restructuring charges); "ai": the first annual
        report tying AI to efficiency; "synergy": completed deals (8-K Item 2.01) and the
        synergies the company put a number on."""
        if not 1 <= years <= 10:
            raise ValueError("years must be between 1 and 10")
        if kind not in PROMISE_KINDS:
            raise ValueError(f"kind must be one of {PROMISE_KINDS}")
        names = self.company_set(tickers, peer_set, run_id)
        built, notes = self.companies(names, years=years + 2)
        until = date.today()
        since = until - timedelta(days=round(365.25 * years))
        if kind == "cost":
            report, texts = self._proof(built, since, until)
        else:
            report, texts = self._other_promises(kind, built, since, until, years, notes)
            report["since"], report["until"] = since.isoformat(), until.isoformat()
        report["kind"] = kind
        report["notes"] = notes
        study_id = make_run_id(
            {
                "kind": "proof",
                "promise": kind,
                "companies": sorted(built),
                "until": until,
                "years": years,
                "rules": report["rules"],
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        save_study("proof", study_id, report, texts, self.root)
        return report

    def _other_promises(
        self,
        kind: str,
        built: dict[str, CompanyData],
        since: date,
        until: date,
        years: int,
        notes: list[str],
    ) -> tuple[dict[str, Any], dict[str, str]]:
        topics = scanners.topics_from(self.method.texts.get("scanners"))
        rules = proof_mod.rules_from(self.method.texts.get("proof"))
        reports = self._annual_reports(built, years, notes)
        texts: dict[str, str] = {}
        if kind == "ai":
            programs = scanners.ai_promises(built, reports, topics["ai_promise"]["statement"])
            note = (
                "A promise is the first annual report (of those read) that ties AI or "
                "automation to efficiency, productivity or lower costs. Core cost is then "
                "measured against the others' median change. It shows what happened, not why."
            )
        else:
            programs = []
            topic = topics["synergy"]["promise"]
            params = scanners.params_from(self.method.texts.get("scanners"))
            for ticker, company in built.items():
                found, deal_texts = radar_mod.events(self.sec, ticker, company.cik, since, until)
                deals = [
                    {
                        "end": e["filed"],
                        "source": "deal completed (8-K Item 2.01)",
                        "url": e["url"],
                        "deal_quote": e["quote"],
                    }
                    for e in found
                    if e["signal"] == "deal_completed"
                ]
                facts = self.sec.companyfacts(company.cik)
                for year in scanners.deal_years(company, facts, params["deal_min_share"]):
                    if year["end"] >= since.isoformat() and not any(
                        abs((date.fromisoformat(d["end"]) - date.fromisoformat(year["end"])).days)
                        <= 365
                        for d in deals
                    ):
                        deals.append(
                            {
                                **year,
                                "source": "acquisitions of "
                                f"{year['acquisitions_share_pct']:.0%} of revenue in the year",
                                "url": "",
                            }
                        )
                for deal in deals:
                    later = [r for r in reports.get(ticker, []) if r["filed"] >= deal["end"]]
                    texts_to_read = [min(later, key=lambda r: r["filed"])] if later else []
                    quotes = [
                        q
                        for report in texts_to_read
                        for q in annual.matching_sentences(
                            report["text"], topic.words, topic.also, topic.needs_number, limit=3
                        )
                    ]
                    # deal press releases (8-K exhibits) are where synergy targets are named
                    end = date.fromisoformat(deal["end"])
                    found_8k, hit_texts = search_filings(
                        self.sec,
                        "synergies",
                        {ticker: company.cik},
                        ["8-K"],
                        end - timedelta(days=400),
                        min(end + timedelta(days=200), until),
                        limit=5,
                    )
                    for hit in found_8k["hits"]:
                        quotes += [
                            q
                            for q in hit["quotes"]
                            if re.search(r"\$\s?\d|\d\s?%|\d+(?:\.\d+)?\s+(?:million|billion)", q)
                        ]
                    texts.update(hit_texts)
                    programs.append(
                        {
                            **{k: v for k, v in deal.items() if k != "end"},
                            "ticker": ticker,
                            "filed": deal["end"],
                            "quotes": quotes,
                            "headline": {},
                            "synergy_figure_found": bool(quotes),
                            "read": texts_to_read[0]["url"] if texts_to_read else "",
                        }
                    )
                texts.update(deal_texts)
            note = (
                "A program is a deal year: cash paid for acquisitions of at least "
                f"{params['deal_min_share']:.0%} of revenue, or an 8-K Item 2.01. Quotes are "
                "sentences about synergies with a number, from the next annual report. Core "
                "cost of the combined company is measured against the others' median change; a "
                "deal also changes revenue and mix, so read it with care."
            )
        # a cost program near the promise moves core cost too, so the change can't be
        # credited to the AI statement or the deal alone
        actions, _ = cost_actions(self.sec, {t: c.cik for t, c in built.items()}, since, until)
        cost_dates = {
            t: [a["filed"] for a in actions["actions"] if a["ticker"] == t]
            + [p["filed"] for p in proof_mod.charge_programs(t, proof_mod.series(c), [], rules)]
            for t, c in built.items()
        }
        window = scanners.params_from(self.method.texts.get("scanners"))["overlap_days"]
        for program in programs:
            when = date.fromisoformat(program["filed"])
            near = sorted(
                d
                for d in cost_dates.get(program["ticker"], [])
                if abs((date.fromisoformat(d) - when).days) <= window
            )
            if near:
                program["overlaps_cost_program"] = near
            for i, quote in enumerate(program.get("quotes", [])):
                texts[f"promise-{program['ticker']}-{program['filed']}-{i}"] = quote
        return proof_mod.measure_programs(built, programs, rules, note), texts

    def _annual_reports(
        self, built: dict[str, CompanyData], count: int, notes: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        reports: dict[str, list[dict[str, Any]]] = {}
        for ticker, company in built.items():
            found = annual.annual_reports(self.sec, company.cik, count=count)
            if found:
                reports[ticker] = found
            else:
                notes.append(f"{ticker}: no 10-K found")
        return reports

    def scan_filings(
        self,
        kind: str,
        tickers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Scan the companies' annual reports: "ai_index", "ai_governance", "tariffs" or
        "headcount"."""
        topics = scanners.topics_from(self.method.texts.get("scanners"))
        custom = sorted(set(topics) - set(SCAN_KINDS) - {"ai_promise", "synergy"})
        if kind not in SCAN_KINDS and kind not in custom:
            raise ValueError(f"kind must be one of {SCAN_KINDS + tuple(custom)}")
        names = self.company_set(tickers, peer_set, run_id)
        built, notes = self.companies(names, years=4)
        reports = self._annual_reports(built, 2 if kind == "headcount" else 1, notes)
        built = {t: c for t, c in built.items() if t in reports}
        latest = {t: r[0] for t, r in reports.items()}
        if kind in custom:
            report = scanners.generic(built, latest, topics[kind], kind)
        elif kind == "ai_index":
            report = scanners.ai_index(built, latest, topics["ai_index"])
        elif kind == "ai_governance":
            report = scanners.ai_governance(built, latest, topics["ai_governance"])
        elif kind == "tariffs":
            quarterlies = {
                t: q for t, c in built.items() if (q := annual.latest_quarterly(self.sec, c.cik))
            }
            report = scanners.tariffs(built, latest, quarterlies, topics["tariffs"])
        else:
            until = date.today()
            actions, _ = cost_actions(
                self.sec, {t: c.cik for t, c in built.items()}, until - timedelta(days=730), until
            )
            cuts: dict[str, list[dict[str, Any]]] = {}
            for action in actions["actions"]:
                cuts.setdefault(action["ticker"], []).append(action)
            report = scanners.headcount(built, reports, cuts)
        report["notes"] = notes
        report["untrusted_text"] = True
        texts = {}
        for row in report["companies"]:
            quotes = row.get("quotes") or {}
            flat = [q for v in quotes.values() for q in v] if isinstance(quotes, dict) else []
            flat += [t["quote"] for t in row.get("topics", {}).values() if t.get("quote")]
            flat += [row["quote"]] if row.get("quote") else []
            for i, quote in enumerate(flat):
                texts[f"scan-{row['ticker']}-{i}"] = quote
        study_id = make_run_id(
            {
                "kind": "scan",
                "scan": kind,
                "companies": sorted(built),
                "reports": sorted(r["accn"] for r in latest.values()),
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        save_study("scan", study_id, report, texts, self.root)
        return report

    def turning_points(
        self,
        tickers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
        days: int | None = None,
    ) -> dict[str, Any]:
        """Rank companies by how strong their turning point is, with checked evidence."""
        names = self.company_set(tickers, peer_set, run_id)
        _, params = radar_mod.rules_from(self.method.texts.get("radar"))
        window = int(days or params["window_days"])
        if not 30 <= window <= 1095:
            raise ValueError("days must be between 30 and 1095")
        built, notes = self.companies(names, years=6)
        until = date.today()
        proof, proof_texts = self._proof(built, until - timedelta(days=round(365.25 * 4)), until)
        report, texts = radar_mod.scan(
            self.sec,
            built,
            until - timedelta(days=window),
            until,
            self.method.texts.get("radar"),
            proof,
        )
        report["notes"] = notes
        report["proof_summary"] = proof["summary"]
        study_id = make_run_id(
            {
                "kind": "radar",
                "companies": sorted(built),
                "until": until,
                "days": window,
                "weights": report["weights"],
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        save_study("radar", study_id, report, {**proof_texts, **texts}, self.root)
        return report

    def verify_brief(self, study_id: str, draft: str, kind: str = "radar") -> dict[str, Any]:
        """Check a draft written from a saved study (a radar watch, a baseline, a meeting
        brief, a scan): every number must come from the study, every quote must appear word
        for word in the filings it read. Tags start with the kind: [r:radar.companies...]."""
        if len(draft) > MAX_DRAFT_CHARS:
            raise ValueError("draft is too long to verify in one call; split it")
        report, corpus = load_study(kind, study_id, self.root)
        checked = check_draft({}, draft, corpus, {kind: report})
        checked["problems"] += label_problems(draft)
        checked["passed"] = not checked["problems"]
        checked["study_id"] = study_id
        return checked

    # -- Day-Zero kickoff pack ------------------------------------------------------------
    def kickoff_pack(
        self,
        ticker: str,
        case_type: str,
        peers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """The first-week fact base for a cost, growth, pricing or M&A case, checked."""
        if case_type not in kickoff_mod.CASE_TYPES:
            raise ValueError(f"case_type must be one of {kickoff_mod.CASE_TYPES}")
        if run_id:
            run = load_run(run_id, self.root)
        else:
            others = peers or list(self.method.peer_sets.get(peer_set or "", []))
            if not others:
                raise ValueError("give peers, a peer set or a run")
            run = self.run_benchmark(ticker, others)
        run_id = run["meta"]["run_id"]
        target = run["target"]
        built, notes = self.companies([target, *run["peers"]], years=6)
        company = built[target]
        sub = self.sec.submissions(company.cik)
        until = date.today()
        events, texts = radar_mod.events(
            self.sec, target, company.cik, until - timedelta(days=365), until
        )
        questions, requests = kickoff_mod.lists_from(self.method.texts.get("kickoff"), case_type)
        facts: dict[str, Any] = {
            "target": target,
            "name": company.name,
            "case_type": case_type,
            "run_id": run_id,
            "peers": run["peers"],
            "until": until.isoformat(),
            "notes": notes,
            "profile": {
                "sic": sub.get("sicDescription"),
                "state": sub.get("stateOfIncorporation"),
                "fiscal_year_end": sub.get("fiscalYearEnd"),
                "exchanges": sub.get("exchanges"),
            },
            "years": kickoff_mod.five_years(company),
            "events": sorted(events, key=lambda e: e["filed"], reverse=True),
            "questions": questions,
            "requests": requests,
        }
        latest = annual.annual_reports(self.sec, company.cik, count=1)
        if case_type == "cost":
            stake = self.value_at_stake(run_id)
            meeting = meeting_mod.compose(run, stake, [], [], {}, {})
            facts["gaps"], facts["value"] = meeting["gaps"], meeting["value"]
            proof, proof_texts = self._proof(
                built, until - timedelta(days=round(365.25 * 4)), until
            )
            texts.update(proof_texts)
            facts["record"] = [
                {
                    "filed": p["filed"],
                    "source": p.get("source", ""),
                    "verdict": p["verdict"],
                    "vs_peers_pts": (p.get("latest") or p.get("next") or {}).get("vs_peers_pts"),
                }
                for p in proof["programs"]
                if p["ticker"] == target
            ]
            staff = scanners.employees_in(latest[0]["text"]) if latest else None
            revenue = company.periods[0].values.get("revenue")
            if staff and revenue:
                facts["employees"] = {
                    "count": staff[0],
                    "quote": staff[1],
                    "revenue_per_employee_usd": revenue / staff[0],
                }
                texts["kickoff-employees"] = staff[1]
        elif case_type == "growth":
            mine = kickoff_mod.cagr(company)
            peer_growth = [
                g
                for t, c in built.items()
                if t != target and (g := kickoff_mod.cagr(c)) is not None
            ]
            if mine is not None and peer_growth:
                facts["cagr"] = {
                    "target_pct": mine,
                    "peer_median_pct": statistics.median(peer_growth),
                }
            facts["sm_trend"] = kickoff_mod.trend(run, "sm_pct")
            facts["rd_trend"] = kickoff_mod.trend(run, "rd_pct")
        elif case_type == "pricing":
            facts["gm_trend"] = kickoff_mod.trend(run, "gross_margin_pct")
            topics = scanners.topics_from(self.method.texts.get("scanners"))
            if latest:
                found = scanners.scan_topic(latest[0]["text"], topics["tariffs"]["quantified"])
                talk = scanners.scan_topic(latest[0]["text"], topics["tariffs"]["talk"])
                facts["tariffs"] = {"hits": talk["hits"], "quotes": found["quotes"]}
                for i, quote in enumerate(found["quotes"]):
                    texts[f"kickoff-tariff-{i}"] = quote
        else:
            params = scanners.params_from(self.method.texts.get("scanners"))
            facts["deals"] = scanners.deal_years(
                company, self.sec.companyfacts(company.cik), params["deal_min_share"]
            )
            facts["impairments"] = [e for e in events if e["signal"] == "impairment"]
        page = kickoff_mod.render(facts)
        study_id = make_run_id(
            {
                "kind": "kickoff",
                "run_id": run_id,
                "case": case_type,
                "until": until,
                "engine": ENGINE_VERSION,
            }
        )
        facts["study_id"] = study_id
        folder = save_study("kickoff", study_id, facts, texts, self.root)
        (folder / "kickoff.md").write_text(page, encoding="utf-8")
        checked = self.verify_brief(study_id, page, kind="kickoff")
        return {"study_id": study_id, "run_id": run_id, "page": page, "checked": checked}

    # -- public-sector opportunity scout -------------------------------------------------
    def public_sector_scout(
        self,
        file_path: str | None = None,
        live: bool = False,
        days: int = 14,
        as_of: str | None = None,
    ) -> dict[str, Any]:
        """Tenders that fit the offer, with requirements checklists. Live needs SAM_API_KEY."""
        words, _ = tenders_mod.rules_from(self.method.texts.get("tenders"))
        if live:
            naics = [c.strip() for c in words.get("naics", "").split(",") if c.strip()]
            data = tenders_mod.fetch_live(naics, days)
        elif file_path:
            data = tenders_mod.load_file(Path(file_path).expanduser())
        else:
            raise ValueError("give a saved file, or live=True with SAM_API_KEY set")
        today = date.fromisoformat(as_of) if as_of else date.today()
        report = tenders_mod.scout(data, self.method.texts.get("tenders"), today)
        study_id = make_run_id({"kind": "tenders", "report": report})
        report["study_id"] = study_id
        save_study("tenders", study_id, report, None, self.root)
        return report

    # -- issue tree and interviews -------------------------------------------------------
    def check_issue_tree(self, tree_markdown: str) -> dict[str, Any]:
        """Check an issue tree and lay out the work plan and data requests."""
        report = plan_mod.check_tree(plan_mod.parse_tree(tree_markdown))
        study_id = make_run_id({"kind": "plan", "report": report})
        report["study_id"] = study_id
        save_study("plan", study_id, report, None, self.root)
        return report

    def interview_guide(self, hypotheses: list[str]) -> dict[str, Any]:
        if not 1 <= len(hypotheses) <= 12:
            raise ValueError("give 1 to 12 hypotheses")
        return {"guide": plan_mod.interview_guide(hypotheses)}

    def check_synthesis(
        self, notes_paths: list[str], draft: str, hypotheses: list[str]
    ) -> dict[str, Any]:
        """Check an interview synthesis against the notes it claims to quote."""
        notes = {
            Path(p).name: Path(p).expanduser().read_text(encoding="utf-8") for p in notes_paths
        }
        result = plan_mod.check_synthesis(notes, draft, hypotheses)
        result["problems"] += label_problems(draft)
        result["passed"] = not result["problems"]
        return result

    # -- method-to-agent factory -------------------------------------------------------
    def check_method(self, method_dir: str | None = None) -> dict[str, Any]:
        """List anything in the method files that a tool couldn't use."""
        folder = Path(method_dir).expanduser() if method_dir else METHOD_DIR
        return factory.check_method(folder)

    # -- knowledge graph ----------------------------------------------------------------
    def company_graph(self, ticker: str | None = None) -> dict[str, Any]:
        """Rebuild the graph from every saved run and study; with a ticker, return that
        company's neighborhood, else the graph's counts."""
        graph = graph_mod.build_graph(self.root)
        (self.root / "graph.json").write_text(json.dumps(graph, default=str), encoding="utf-8")
        if ticker:
            return graph_mod.neighborhood(graph, ticker)
        return {
            "counts": graph["counts"],
            "path": str(self.root / "graph.json"),
            "note": graph["note"],
        }

    # -- quality gate -------------------------------------------------------------------
    def quality_gate(self, repo: str | None = None) -> dict[str, Any]:
        """Run every tool against the known answers in gate/gold.json."""
        root = Path(repo).expanduser() if repo else Path(__file__).resolve().parent.parent
        if not (root / "gate" / "gold.json").exists():
            raise ValueError(f"no gate/gold.json under {root}")
        return gate_mod.run_gate(root, self.method.texts)

    # -- case simulator -----------------------------------------------------------------
    def new_case(self, run_id: str, seed: int = 7) -> dict[str, Any]:
        """A practice case from a run; the answers stay in the saved case."""
        case = casesim.new_case(load_run(run_id, self.root), seed)
        case_id = make_run_id({"kind": "case", "run_id": run_id, "seed": seed})
        save_study("case", case_id, case, None, self.root)
        public = [{k: v for k, v in q.items() if k != "answer"} for q in case["questions"]]
        return {
            "case_id": case_id,
            "facts": case["facts"],
            "questions": public,
            "note": case["note"],
        }

    def check_case(self, case_id: str, answers: list[str]) -> dict[str, Any]:
        case, _ = load_study("case", case_id, self.root)
        return {"case_id": case_id, **casesim.check_answers(case, answers)}

    # -- AI savings map -----------------------------------------------------------------
    def ai_savings_map(self, run_id: str, assumptions_path: str | None = None) -> dict[str, Any]:
        """Savings ranges by function: the run's cost pools times the expert assumptions
        (method/levers.md by default, which ships empty)."""
        run = load_run(run_id, self.root)
        if assumptions_path:
            text = Path(assumptions_path).expanduser().read_text(encoding="utf-8")
        else:
            text = self.method.texts.get("levers") or ""
        made_up = "made-up" in text[:300].lower() or "made up" in text[:300].lower()
        report = levers_mod.savings_map(run, text, made_up)
        study_id = make_run_id({"kind": "levers", "report": report, "engine": ENGINE_VERSION})
        report["study_id"] = study_id
        save_study("levers", study_id, report, None, self.root)
        return report

    # -- client data intake ------------------------------------------------------------
    def check_intake(
        self, trial_balance_csv: str, reported_csv: str, made_up: bool = False
    ) -> dict[str, Any]:
        """Map a client's trial balance to the taxonomy and tie it to the reported P&L."""
        tb = intake_mod.read_rows(
            Path(trial_balance_csv).expanduser(), ("account_id", "account_name", "amount_usd")
        )
        reported = {
            r["line"]: float(r["amount_usd"])
            for r in intake_mod.read_rows(Path(reported_csv).expanduser(), ("line", "amount_usd"))
        }
        report = intake_mod.check_intake(tb, reported, self.method.texts.get("intake"), made_up)
        study_id = make_run_id({"kind": "intake", "report": report, "engine": ENGINE_VERSION})
        report["study_id"] = study_id
        save_study("intake", study_id, report, None, self.root)
        return report

    # -- Value Assurance --------------------------------------------------------------
    def value_assurance(
        self,
        tracker_csv: str,
        actuals_csv: str,
        company: str,
        made_up: bool = False,
        as_of: str | None = None,
    ) -> dict[str, Any]:
        """Forecast, run rate and flags for a transformation's initiatives, with a checked
        weekly update. Works on the client's tracker; say made_up=True for invented data."""
        tracker = value_mod.read_tracker(Path(tracker_csv).expanduser())
        actuals = value_mod.read_actuals(Path(actuals_csv).expanduser())
        today = date.fromisoformat(as_of) if as_of else date.today()
        report = value_mod.assess(tracker, actuals, today, self.method.texts.get("value"), made_up)
        report["company"] = company
        page = value_mod.weekly_update(report, company)
        study_id = make_run_id({"kind": "value", "report": report, "engine": ENGINE_VERSION})
        report["study_id"] = study_id
        folder = save_study("value", study_id, report, None, self.root)
        (folder / "weekly_update.md").write_text(page, encoding="utf-8")
        checked = self.verify_brief(study_id, page, kind="value")
        return {"study_id": study_id, "report": report, "page": page, "checked": checked}

    # -- restructuring atlas ------------------------------------------------------------
    def restructuring_atlas(
        self, peer_sets: list[str] | None = None, years: int = 6
    ) -> dict[str, Any]:
        """Promise vs. Proof on several peer sets, added up by sector and year."""
        names = peer_sets or sorted(self.method.peer_sets)
        unknown = [n for n in names if n not in self.method.peer_sets]
        if unknown:
            raise ValueError(f"unknown peer sets {unknown}; known: {sorted(self.method.peer_sets)}")
        reports = {name: self.promise_vs_proof(peer_set=name, years=years) for name in names}
        report = atlas_mod.atlas(reports)
        report["years"] = years
        report["studies"] = {name: r["study_id"] for name, r in reports.items()}
        texts: dict[str, str] = {}
        for name, r in reports.items():
            for i, p in enumerate(r["programs"]):
                for j, quote in enumerate(p.get("quotes", [])):
                    texts[f"atlas-{name}-{i}-{j}"] = quote
        study_id = make_run_id(
            {
                "kind": "atlas",
                "sets": names,
                "years": years,
                "studies": report["studies"],
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        save_study("atlas", study_id, report, texts, self.root)
        return report

    # -- benchmark analyst ------------------------------------------------------------
    def benchmark_question(
        self,
        metric: str,
        year: int,
        tickers: list[str] | None = None,
        peer_set: str | None = None,
        min_revenue: float | None = None,
        per_revenue: bool = True,
        highlight: list[str] | None = None,
    ) -> dict[str, Any]:
        """One metric across companies for a calendar year, from the SEC's XBRL frames,
        with the spread and a bar chart. Companies: tickers, a peer set, or every filer
        with revenue above min_revenue (default $1 billion)."""
        names = (
            list(self.method.peer_sets[peer_set]) if peer_set in self.method.peer_sets else tickers
        )
        report = frames_mod.benchmark_question(
            self.sec, self.method, metric, year, names, min_revenue, per_revenue
        )
        study_id = make_run_id(
            {
                "kind": "frames",
                "metric": metric,
                "year": year,
                "set": sorted(names or []),
                "floor": min_revenue,
                "per_revenue": per_revenue,
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        folder = save_study("frames", study_id, report, None, self.root)
        svg = frames_mod.chart_svg(report, highlight)
        (folder / "chart.svg").write_text(svg, encoding="utf-8")
        report["chart_svg_path"] = str(folder / "chart.svg")
        return report

    # -- first-meeting brief ----------------------------------------------------------
    def meeting_brief(
        self,
        ticker: str,
        peers: list[str] | None = None,
        peer_set: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """One checked page before a first meeting: costs against peers, what changed in
        the last year, the track record on cost programs, value at stake, three questions."""
        if run_id:
            run = load_run(run_id, self.root)
        else:
            others = peers or list(self.method.peer_sets.get(peer_set or "", []))
            if not others:
                raise ValueError(
                    f"give peers, a peer set or a run; sets: {sorted(self.method.peer_sets)}"
                )
            run = self.run_benchmark(ticker, others)
            run_id = run["meta"]["run_id"]
        stake = self.value_at_stake(run_id)
        target = run["target"]
        built, notes = self.companies([target, *run["peers"]], years=6)
        until = date.today()
        since = until - timedelta(days=365)
        events, texts = radar_mod.events(self.sec, target, built[target].cik, since, until)
        proof, proof_texts = self._proof(built, until - timedelta(days=round(365.25 * 4)), until)
        programs = [p for p in proof["programs"] if p["ticker"] == target]
        facts = meeting_mod.compose(
            run,
            stake,
            events,
            programs,
            radar_mod.metrics(built).get(target, {}),
            meeting_mod.questions_from(self.method.texts.get("meeting")),
        )
        facts.update({"since": since.isoformat(), "until": until.isoformat(), "notes": notes})
        page = meeting_mod.render(facts, since.isoformat(), until.isoformat())
        study_id = make_run_id(
            {"kind": "meeting", "run_id": run_id, "until": until, "engine": ENGINE_VERSION}
        )
        facts["study_id"] = study_id
        folder = save_study("meeting", study_id, facts, {**texts, **proof_texts}, self.root)
        (folder / "brief.md").write_text(page, encoding="utf-8")
        checked = self.verify_brief(study_id, page, kind="meeting")
        return {"study_id": study_id, "run_id": run_id, "page": page, "checked": checked}

    # -- fair baseline ------------------------------------------------------------------
    def fair_baseline(
        self,
        ticker: str,
        peers: list[str] | None = None,
        peer_set: str | None = None,
        base: str | None = None,
    ) -> dict[str, Any]:
        """Naive and fair savings since a base year, with the peers' median change taken out."""
        target = ticker.strip().upper()
        if peers:
            others = [p.strip().upper() for p in peers if p.strip()]
        elif peer_set in self.method.peer_sets:
            others = list(self.method.peer_sets[peer_set])
        else:
            raise ValueError(
                f"give peers or a peer set; known sets: {sorted(self.method.peer_sets)}"
            )
        others = [p for p in dict.fromkeys(others) if p != target]
        names = self.company_set([target, *others])
        built, notes = self.companies(names, years=8)
        if target not in built:
            raise ValueError(f"no usable data for {target}: {notes}")
        latest = built[target].periods[0].end
        base_when = date.fromisoformat(base) if base else latest.replace(year=latest.year - 3)
        found, texts = radar_mod.events(
            self.sec, target, built[target].cik, base_when, date.today()
        )
        deals = [e for e in found if e["signal"] == "deal_completed"]
        rules = baseline_mod.rules_from(self.method.texts.get("baseline"))
        report = baseline_mod.fair_baseline(
            built[target], {t: c for t, c in built.items() if t != target}, base_when, rules, deals
        )
        report["notes"] = notes
        report["deals"] = deals
        study_id = make_run_id(
            {
                "kind": "baseline",
                "target": target,
                "peers": report["peers"],
                "base": report["base_end"],
                "latest": latest,
                "rules": rules,
                "engine": ENGINE_VERSION,
            }
        )
        report["study_id"] = study_id
        save_study("baseline", study_id, report, texts, self.root)
        return report

    # -- Deck Proof -------------------------------------------------------------------
    def check_deck(
        self, path: str, run_id: str | None = None, sources_csv: str | None = None
    ) -> dict[str, Any]:
        """Check every number in a .pptx: totals, growth, the same number on two slides,
        and numbers against a Day-One run or a source table."""
        deck = Path(path).expanduser()
        if not deck.is_file():
            raise ValueError(f"no such deck: {path}")
        run = corpus = extra = None
        if run_id:
            run = load_run(run_id, self.root)
            _, corpus = load_evidence(run_id, self.root)
            extra = self._checkable_extras(run_id)
        sources = load_sources(Path(sources_csv).expanduser()) if sources_csv else None
        report = check_deck(deck, run, corpus or "", sources, extra)
        if run_id:
            report["run_id"] = run_id
        return report

    def method_text(self, section: str) -> dict[str, Any]:
        if section not in self.method.texts:
            raise ValueError(f"unknown section; choose from {sorted(self.method.texts)}")
        return {
            "section": section,
            "version": self.method.version,
            "text": self.method.texts[section],
        }


def summary(result: dict[str, Any]) -> dict[str, Any]:
    """What a model needs to draft from: every number paired with the key that cites it."""
    target, p0 = result["target"], result["stats"].get("p0", {})

    def cite(value: Any, key: str) -> dict[str, Any]:
        return {"value": value, "key": key}

    table = []
    for metric in result["metrics"]:
        st = p0.get(metric)
        if not st or "target" not in st:
            continue
        base = f"stats.p0.{metric}"
        table.append(
            {
                "metric": metric,
                "label": LABELS.get(metric, metric),
                "target": cite(st["target"], f"{base}.target"),
                "median": cite(st["median"], f"{base}.median"),
                "best_quartile": cite(st["best_quartile"], f"{base}.best_quartile"),
                "gap_pts": cite(st["gap_pts"], f"{base}.gap_pts"),
                "rank": f"{st['rank']} of {st['of']} (1 = highest)",
                "peers_compared": st["n"],
            }
        )
    sizing = []
    for key, line in result["sizing"]["lines"].items():
        entry: dict[str, Any] = {
            "line": line["bucket"],
            "share": cite(line["share"], f"sizing.lines.{key}.share"),
        }
        if "conservative_usd" in line:
            entry["conservative_usd"] = cite(
                line["conservative_usd"], f"sizing.lines.{key}.conservative_usd"
            )
            entry["stretch_usd"] = cite(line["stretch_usd"], f"sizing.lines.{key}.stretch_usd")
            entry["sense_check"] = line["sense_check"]
        else:
            entry["note"] = line.get("note", "")
        sizing.append(entry)
    period = result["companies"][target]["periods"][0]
    return {
        "run_id": result["meta"]["run_id"],
        "target": target,
        "name": result["companies"][target]["name"],
        "peers": result["peers"],
        "mode": result["mode"],
        "latest_year_end": period["end"],
        "alignment": result["alignment"],
        "revenue": cite(
            period["values"]["revenue"], f"companies.{target}.periods.0.values.revenue"
        ),
        "table": table,
        "sizing": sizing,
        "totals": {
            "conservative_usd": cite(
                result["sizing"]["total_conservative_usd"], "sizing.total_conservative_usd"
            ),
            "stretch_usd": cite(result["sizing"]["total_stretch_usd"], "sizing.total_stretch_usd"),
        },
        "flags": result["flags"],
        "how_to_cite": "Write each number as given (rounding is fine) and put its key right "
        "after it, like 34.5% [r:stats.p0.sm_pct.target]. Never compute a new number.",
    }
