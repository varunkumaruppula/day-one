"""Filing scanners: what companies say in their annual reports, compared across a set.

- AI value index: how much a company talks about AI and AI agents, next to what it
  spends on R&D and how its core cost moved against the others.
- AI governance benchmark: which AI risk and governance topics each 10-K covers.
- Tariff exposure X-ray: how much each company discusses tariffs, with numbers and
  sourcing countries, in its 10-K and latest 10-Q.
- Headcount view: employees from each 10-K, revenue and core cost per employee, and
  announced workforce cuts.
- AI promises: the first annual report that ties AI to efficiency, for Promise vs. Proof.

Word lists and weights live in method/scanners.md. Counts show how much a company talks
about a topic, not how well it does it.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass
from typing import Any

from .annual import count, matching_sentences, section, word_pattern
from .engine import CompanyData
from .method import parse_tables
from .proof import series
from .search import _sentences


@dataclass(frozen=True)
class Topic:
    name: str
    words: re.Pattern[str] | None
    also: tuple[re.Pattern[str], ...]
    section: str
    needs_number: bool
    weight: float


def topics_from(text: str | None) -> dict[str, dict[str, Topic]]:
    """{scanner: {topic: Topic}} from method/scanners.md."""
    found: dict[str, dict[str, Topic]] = {}
    for table in parse_tables(text or ""):
        for row in table:
            scanner, name = row.get("Scanner", "").strip(), row.get("Topic", "").strip()
            if not scanner or not name:
                continue
            found.setdefault(scanner, {})[name] = Topic(
                name,
                word_pattern(row.get("Words", "")),
                tuple(
                    pattern
                    for group in row.get("Also needs", "").split(";")
                    if (pattern := word_pattern(group)) is not None
                ),
                row.get("Section", "").strip(),
                row.get("Number needed", "").strip().lower() == "yes",
                float(row.get("Weight", "1") or 1),
            )
    return found


DEFAULT_PARAMS = {"deal_min_share": 0.05, "overlap_days": 365.0}


def params_from(text: str | None) -> dict[str, float]:
    params = dict(DEFAULT_PARAMS)
    for table in parse_tables(text or ""):
        for row in table:
            name, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if name in params and value:
                params[name] = (
                    float(value.rstrip("%")) / 100 if value.endswith("%") else float(value)
                )
    return params


def deal_years(
    company: CompanyData, companyfacts: dict[str, Any], min_share: float
) -> list[dict[str, Any]]:
    """Fiscal years in which the company paid at least `min_share` of revenue in cash for
    acquisitions, from its cash flow statement."""
    from .facts import annual_facts

    spend = annual_facts(companyfacts, "PaymentsToAcquireBusinessesNetOfCashAcquired")
    years = []
    for period in company.periods:
        fact = spend.get(period.end)
        revenue = period.values.get("revenue")
        if fact and revenue and fact.value / revenue >= min_share:
            years.append(
                {
                    "end": period.end.isoformat(),
                    "acquisitions_usd": fact.value,
                    "acquisitions_share_pct": fact.value / revenue,
                    "accn": fact.accn,
                }
            )
    return years


def scan_topic(text: str, topic: Topic, limit: int = 3) -> dict[str, Any]:
    """Word hits, matching sentences and up to `limit` verbatim quotes for one topic."""
    region = section(text, topic.section) if topic.section else text
    if topic.section and not region:
        return {"hits": 0, "sentences": 0, "quotes": [], "section_found": False}
    sentences = matching_sentences(
        region, topic.words, topic.also, topic.needs_number, limit=10_000
    )
    return {
        "hits": count(region, topic.words),
        "sentences": len(sentences),
        "quotes": sentences[:limit],
        "section_found": bool(region) if topic.section else True,
    }


def ranks(values: dict[str, float]) -> dict[str, float]:
    """Each value's place in the set from 0 (lowest) to 1 (highest); ties share a place."""
    if len(values) < 2:
        return {k: 0.5 for k in values}
    ordered = sorted(values.values())
    out = {}
    for key, value in values.items():
        below = sum(1 for v in ordered if v < value)
        equal = sum(1 for v in ordered if v == value)
        out[key] = (below + (equal - 1) / 2) / (len(ordered) - 1)
    return out


def _report_meta(report: dict[str, Any]) -> dict[str, Any]:
    return {k: report[k] for k in ("accn", "filed", "form", "url", "words")}


def _share_change(company: CompanyData, key: str, years: int = 2) -> float | None:
    """Change in a line's share of revenue over `years` fiscal years, in points."""
    periods = [p for p in company.periods if key in p.values and p.values.get("revenue")]
    if len(periods) <= years:
        return None
    latest, earlier = periods[0], periods[years]
    return (
        latest.values[key] / latest.values["revenue"]
        - earlier.values[key] / earlier.values["revenue"]
    ) * 100


def _core_change_vs_others(companies: dict[str, CompanyData], years: int = 2) -> dict[str, float]:
    changes = {}
    for ticker, company in companies.items():
        rows = series(company)
        if len(rows) > years:
            changes[ticker] = (rows[-1]["core_pct"] - rows[-1 - years]["core_pct"]) * 100
    return {
        t: c - statistics.median([v for k, v in changes.items() if k != t])
        for t, c in changes.items()
        if len(changes) > 1
    }


def ai_index(
    companies: dict[str, CompanyData],
    reports: dict[str, dict[str, Any]],
    topics: dict[str, Topic],
) -> dict[str, Any]:
    rows: dict[str, dict[str, Any]] = {}
    for ticker, report in reports.items():
        talk = scan_topic(report["text"], topics["talk"])
        agents = scan_topic(report["text"], topics["agents"])
        rows[ticker] = {
            "ticker": ticker,
            "name": companies[ticker].name,
            "report": _report_meta(report),
            "ai_hits": talk["hits"],
            "ai_per_10k_words": talk["hits"] / max(report["words"], 1) * 10_000,
            "agent_hits": agents["hits"],
            "rd_share_change_pts": _share_change(companies[ticker], "rd"),
            "quotes": {"talk": talk["quotes"][:2], "agents": agents["quotes"][:2]},
        }
    cost = _core_change_vs_others(companies)
    for ticker, row in rows.items():
        if ticker in cost:
            row["core_vs_others_pts"] = cost[ticker]
    parts = {
        "talk": ranks({t: r["ai_per_10k_words"] for t, r in rows.items()}),
        "agents": ranks({t: float(r["agent_hits"]) for t, r in rows.items()}),
        "invest": ranks(
            {
                t: r["rd_share_change_pts"]
                for t, r in rows.items()
                if r["rd_share_change_pts"] is not None
            }
        ),
        "cost": ranks(
            {t: -r["core_vs_others_pts"] for t, r in rows.items() if "core_vs_others_pts" in r}
        ),
    }
    for ticker, row in rows.items():
        scored = {k: v[ticker] for k, v in parts.items() if ticker in v}
        weight = sum(topics[k].weight for k in scored if k in topics) or 1.0
        row["ranks"] = scored
        row["index"] = (
            100 * sum(v * topics[k].weight for k, v in scored.items() if k in topics) / weight
        )
    ordered = sorted(rows.values(), key=lambda r: -r["index"])
    return {
        "scanner": "ai_index",
        "companies": ordered,
        "note": "Talk = AI words per 10,000 words of the latest 10-K. Agents = mentions of AI "
        "agents. Invest = change in R&D as a share of revenue over two years. Cost = change in "
        "core cost against the others' median (a fall ranks higher). Each is ranked in the set "
        "from 0 to 1; the index is the weighted average times 100. It measures what companies "
        "say and spend, not what AI delivers.",
    }


def ai_governance(
    companies: dict[str, CompanyData],
    reports: dict[str, dict[str, Any]],
    topics: dict[str, Topic],
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for ticker, report in reports.items():
        covered: dict[str, Any] = {}
        for name, topic in topics.items():
            found = scan_topic(report["text"], topic, limit=1)
            covered[name] = {
                # None: the section to search (such as Item 1A) wasn't found, so unknown
                "covered": found["sentences"] > 0 if found["section_found"] else None,
                "sentences": found["sentences"],
                "quote": (found["quotes"] or [""])[0],
            }
        rows.append(
            {
                "ticker": ticker,
                "name": companies[ticker].name,
                "report": _report_meta(report),
                "topics": covered,
                "covered_count": sum(1 for c in covered.values() if c["covered"]),
                "coverage_pct": sum(1 for c in covered.values() if c["covered"]) / len(covered),
            }
        )
    median = statistics.median([r["coverage_pct"] for r in rows]) if rows else 0.0
    for row in rows:
        row["coverage_vs_median_pts"] = (row["coverage_pct"] - median) * 100
        row["missing"] = [k for k, v in row["topics"].items() if v["covered"] is False]
        row["unknown"] = [k for k, v in row["topics"].items() if v["covered"] is None]
    rows.sort(key=lambda r: (-r["covered_count"], r["ticker"]))
    return {
        "scanner": "ai_governance",
        "topics": list(topics),
        "median_coverage_pct": median,
        "companies": rows,
        "note": "A topic is covered when the latest 10-K has at least one matching sentence. "
        "This reads disclosure, not practice; proxy statements may say more about board "
        "oversight.",
    }


def tariffs(
    companies: dict[str, CompanyData],
    reports: dict[str, dict[str, Any]],
    quarterlies: dict[str, dict[str, Any]],
    topics: dict[str, Topic],
) -> dict[str, Any]:
    countries = topics["sourcing"].words
    rows: dict[str, dict[str, Any]] = {}
    for ticker, report in reports.items():
        newer = quarterlies.get(ticker)
        texts = [report] + ([newer] if newer and newer["filed"] > report["filed"] else [])
        words = sum(t["words"] for t in texts)
        talk = sum(scan_topic(t["text"], topics["talk"])["hits"] for t in texts)
        quantified: list[str] = []
        sourcing: list[str] = []
        for t in texts:
            quantified += scan_topic(t["text"], topics["quantified"], limit=50)["quotes"]
            sourcing += scan_topic(t["text"], topics["sourcing"], limit=50)["quotes"]
        named = sorted(
            {m.group(0).strip() for q in sourcing for m in countries.finditer(q)}
            if countries
            else set()
        )
        rows[ticker] = {
            "ticker": ticker,
            "name": companies[ticker].name,
            "reports": [_report_meta(t) for t in texts],
            "tariff_hits": talk,
            "tariff_per_10k_words": talk / max(words, 1) * 10_000,
            "quantified_sentences": len(quantified),
            "countries": named,
            "quotes": {"quantified": quantified[:3], "sourcing": sourcing[:2]},
        }
    parts = {
        "talk": ranks({t: r["tariff_per_10k_words"] for t, r in rows.items()}),
        "quantified": ranks({t: float(r["quantified_sentences"]) for t, r in rows.items()}),
        "sourcing": ranks({t: float(len(r["countries"])) for t, r in rows.items()}),
    }
    total = sum(topics[k].weight for k in parts) or 1.0
    for ticker, row in rows.items():
        row["score"] = 100 * sum(parts[k][ticker] * topics[k].weight for k in parts) / total
    ordered = sorted(rows.values(), key=lambda r: -r["score"])
    return {
        "scanner": "tariffs",
        "companies": ordered,
        "note": "Exposure as disclosed: how much each company discusses tariffs (per 10,000 "
        "words of its 10-K and latest 10-Q), how many tariff sentences carry a number, and how "
        "many sourcing countries it names next to tariffs or suppliers. Disclosure is not the "
        "same as exposure; a company may say little about a large risk.",
    }


EMPLOYEES = re.compile(
    r"(?P<n>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?\s+million|\d{3,7})\s+"
    r"(?:(?:full[- ]?time|part[- ]?time|full-|part-|seasonal|temporary|regular|global|total"
    r"|permanent|hourly|salaried|and|or),?\s+){0,6}"
    r"(?:employees|associates|team members|people)\b",
    re.I,
)


def employees_in(text: str) -> tuple[float, str] | None:
    """The employee count a 10-K states, with its sentence: in each dated sentence the first
    count ("As of January 31, we employed 14,300 people, a decrease from 15,300"), and of
    those the largest; with no dated sentence, the largest count the company states."""
    business = section(text, "1")
    found = _employees(business) if business else None
    return found or _employees(text)


def _employees(region: str) -> tuple[float, str] | None:
    # "As of December 31, we employed:" with the number on the next line
    region = re.sub(r":[ \t]*\n", ": ", region)
    dated: list[tuple[float, str]] = []
    undated: list[tuple[float, str]] = []
    for _, sentence in _sentences(region):
        if len(sentence.split()) > 90:
            continue
        match = next((m for m in EMPLOYEES.finditer(sentence) if _count(m.group("n")) >= 50), None)
        if match is None:
            continue
        found = (_count(match.group("n")), sentence.strip())
        if re.search(r"\bas of\b|\btotal\b|worldwide|globally", sentence, re.I):
            dated.append(found)
        elif re.search(r"\b(?:we|our|us)\b", sentence, re.I):  # not a customer's staff
            undated.append(found)
    # several dated counts: teams ("3,600 in sales and marketing") and the total ("8,100
    # across 35 countries"); the total is the largest
    if dated:
        return max(dated)
    return max(undated) if undated else None


def _count(raw: str) -> float:
    raw = raw.lower().replace(",", "")
    return float(raw.split()[0]) * 1e6 if "million" in raw else float(raw)


def headcount(
    companies: dict[str, CompanyData],
    reports: dict[str, list[dict[str, Any]]],
    cuts: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    rows: dict[str, dict[str, Any]] = {}
    for ticker, filed in reports.items():
        if not filed:
            continue
        latest = employees_in(filed[0]["text"])
        if latest is None:
            continue
        company = companies[ticker]
        values = company.periods[0].values
        row: dict[str, Any] = {
            "ticker": ticker,
            "name": company.name,
            "report": _report_meta(filed[0]),
            "fiscal_year_end": company.periods[0].end.isoformat(),
            "employees": latest[0],
            "quote": latest[1],
            "revenue_per_employee_usd": values["revenue"] / latest[0]
            if values.get("revenue")
            else None,
        }
        rows_core = series(company)
        if rows_core:
            core_usd = rows_core[-1]["core_pct"] * rows_core[-1]["revenue"]
            row["core_cost_per_employee_usd"] = core_usd / latest[0]
        if len(filed) > 1:
            prior = employees_in(filed[1]["text"])
            if prior and prior[0]:
                row["employees_prior"] = prior[0]
                row["employee_change_pct"] = latest[0] / prior[0] - 1
        row["workforce_cuts"] = [
            {"filed": c["filed"], "headline": c.get("headline", {}), "url": c.get("url", "")}
            for c in cuts.get(ticker, [])
        ]
        rows[ticker] = row
    for key in ("revenue_per_employee_usd", "core_cost_per_employee_usd"):
        values = {t: r[key] for t, r in rows.items() if r.get(key)}
        for ticker, row in rows.items():
            others = [v for k, v in values.items() if k != ticker]
            if row.get(key) and others:
                row[key.replace("_usd", "_peer_median_usd")] = statistics.median(others)
    ordered = sorted(rows.values(), key=lambda r: -(r.get("revenue_per_employee_usd") or 0))
    return {
        "scanner": "headcount",
        "companies": ordered,
        "note": "Employees as each 10-K states them (the total, as of a date, where given). "
        "Revenue and core cost per employee depend on the business model, contractors and "
        "outsourcing, so compare companies that work alike.",
    }


def ai_promises(
    companies: dict[str, CompanyData],
    reports: dict[str, list[dict[str, Any]]],
    topic: Topic,
) -> list[dict[str, Any]]:
    """For each company, the first annual report (of those read) that ties AI to efficiency,
    as a program for Promise vs. Proof."""
    programs = []
    for ticker, filed in reports.items():
        for report in sorted(filed, key=lambda r: r["filed"]):
            quotes = matching_sentences(report["text"], topic.words, topic.also, limit=2)
            if quotes:
                programs.append(
                    {
                        "ticker": ticker,
                        "source": "AI statement in a 10-K",
                        "filed": report["filed"],
                        "accn": report["accn"],
                        "quotes": quotes,
                        "headline": {},
                        "url": report["url"],
                    }
                )
                break
    return programs


def generic(
    companies: dict[str, CompanyData],
    reports: dict[str, dict[str, Any]],
    topics: dict[str, Topic],
    scanner: str,
) -> dict[str, Any]:
    """A scanner an expert defined in method/scanners.md: which topics each company's
    latest 10-K covers, with a quote each, and how much it discusses them."""
    rows = []
    for ticker, report in reports.items():
        found = {name: scan_topic(report["text"], t, limit=1) for name, t in topics.items()}
        hits = sum(f["hits"] for f in found.values())
        rows.append(
            {
                "ticker": ticker,
                "name": companies[ticker].name,
                "report": _report_meta(report),
                "topics": {
                    name: {
                        "covered": f["sentences"] > 0,
                        "hits": f["hits"],
                        "quote": (f["quotes"] or [""])[0],
                    }
                    for name, f in found.items()
                },
                "covered_count": sum(1 for f in found.values() if f["sentences"] > 0),
                "hits_per_10k_words": hits / max(report["words"], 1) * 10_000,
            }
        )
    rows.sort(key=lambda r: (-r["covered_count"], -r["hits_per_10k_words"]))
    return {
        "scanner": scanner,
        "topics": list(topics),
        "companies": rows,
        "note": f"Scanner '{scanner}' from method/scanners.md. A topic is covered when the "
        "latest 10-K has a matching sentence; hits show how much it is discussed, not how "
        "well a company does it.",
    }
