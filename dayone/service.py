"""Orchestration shared by the MCP server and the command line."""

from __future__ import annotations

import threading
import time
from datetime import date
from pathlib import Path
from typing import Any

from . import __version__
from .engine import ENGINE_VERSION, CompanyData, DataError, benchmark, build_company
from .evidence import company_evidence
from .method import Method, load_method
from .report import utc_now, write_reports
from .sec import SecClient, default_data_dir
from .store import load_evidence, load_run, make_run_id, run_dir, save_evidence, save_run
from .verify import check_draft

FINANCIAL_SIC = range(6000, 6800)  # finance, insurance and real estate
MAX_PEERS, MAX_YEARS, MAX_DRAFT_CHARS = 12, 5, 60_000
COST_LINES = ("cost_of_revenue", "sm", "ga", "sga", "rd", "other_opex")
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
        self.sec = sec or SecClient()
        self.method = method or load_method()
        self.root = root or default_data_dir()
        self._runs = threading.Semaphore(2)  # fair use on a shared server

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
            evidence, _ = load_evidence(run_id, self.root)
            result["reports"] = write_reports(result, run_dir(run_id, self.root), evidence)
            save_run(result, self.root)
            return result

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
        evidence, _ = load_evidence(run_id, self.root)
        write_reports(result, run_dir(run_id, self.root), evidence)
        return payload

    def verify_pack(self, run_id: str, draft: str) -> dict[str, Any]:
        if len(draft) > MAX_DRAFT_CHARS:
            raise ValueError("draft is too long to verify in one call; split it")
        result = load_run(run_id, self.root)
        _, corpus = load_evidence(run_id, self.root)
        report = check_draft(result, draft, corpus)
        report["run_id"] = run_id
        if not corpus:
            report["note"] = "No evidence fetched for this run, so any quotes will fail."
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
