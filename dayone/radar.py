"""Turning Point Radar: companies at a turning point, with checked evidence.

Consulting work often starts at a turning point: a new CEO or CFO, a restructuring, a
write-down, a completed deal, a restatement, an activist investor, or costs and margins
moving against peers. This module finds those moments in SEC filings and in the numbers,
scores them with weights experts set in method/radar.md, and returns everything a brief
needs: what happened, a verbatim quote, a link, and the conversation it may open.

It reports company events by role ("the CEO stepped down"). It never builds a profile of
a person and never reads the names of the people who file ownership forms.
"""

from __future__ import annotations

import re
import statistics
from datetime import date
from typing import Any

from .engine import CompanyData
from .evidence import html_to_text
from .links import archive_url
from .method import _percent, parse_tables
from .proof import series
from .search import _sentences, item_section, iter_filings

ITEMS = {
    "5.02": "leadership",
    "2.05": "restructuring",
    "2.06": "impairment",
    "2.01": "deal_completed",
    "4.02": "restatement",
}
ACTIVIST_FORMS = ("SC 13D", "SC 13D/A", "SCHEDULE 13D", "SCHEDULE 13D/A")
DEFAULT_SIGNALS = {
    "ceo_change": (3.0, "A new leader's first-100-days agenda"),
    "cfo_change": (2.0, "Finance priorities under a new CFO"),
    "other_top_change": (1.0, "Support through a leadership transition"),
    "restructuring": (2.0, "Making this round of cuts last"),
    "repeat_restructuring": (1.0, "Breaking the cycle of repeated cost programs"),
    "weak_track_record": (1.0, "Why past savings did not hold against peers"),
    "impairment": (1.0, "A portfolio review after a write-down"),
    "deal_completed": (1.0, "Integration and synergy capture"),
    "restatement": (3.0, "Finance controls and reporting"),
    "activist_stake": (3.0, "A value-creation plan before an activist sets one"),
    "cost_gap": (2.0, "Cost position against peers"),
    "margin_fall": (2.0, "Margin recovery against peers"),
}
DEFAULT_PARAMS = {"window_days": 365.0, "cost_gap_pts": 3.0, "margin_fall_pts": 2.0}

_ROLE = re.compile(
    r"\b(Chief Executive Officer|Chief Financial Officer|Chief Operating Officer|CEO|CFO|COO"
    r"|(?<!Vice )President)\b"
)
_MOVE = re.compile(
    r"\b(appoint\w*|resign\w*|retire\w*|step(?:s|ped|ping)? down|succeed\w*|successor"
    r"|depart\w*|transition\w*|named|separat\w*)\b",
    re.I,
)
_ROUTINE = re.compile(
    r"severance policy|qualifying termination|letter agreement|offer letter|employment "
    r"agreement|compensat\w*|bonus|equity award|incentive plan|previously reported",
    re.I,
)


def rules_from(text: str | None) -> tuple[dict[str, tuple[float, str]], dict[str, float]]:
    """Signal weights and conversations, and the parameters, from method/radar.md."""
    signals = dict(DEFAULT_SIGNALS)
    params = dict(DEFAULT_PARAMS)
    for table in parse_tables(text or ""):
        for row in table:
            if "Signal" in row and row.get("Weight"):
                key = row["Signal"].strip("` ")
                signals[key] = (
                    float(row["Weight"]),
                    row.get("Conversation", "") or signals.get(key, (0, ""))[1],
                )
            elif row.get("Parameter") in params and row.get("Value"):
                params[row["Parameter"]] = _percent(row["Value"])
    return signals, params


_AS_TITLE = re.compile(r"\bas\s+(?P<title>[^,;(]{3,160})")
_NOT_THEIR_ROLE = re.compile(r"\bto(?: the)?\s+$")  # "reports to the CEO", "adviser to the CEO"


def _role_kind(text: str) -> str | None:
    if re.search(r"Chief Executive Officer|\bCEO\b", text):
        return "ceo_change"
    if re.search(r"Chief Financial Officer|\bCFO\b", text):
        return "cfo_change"
    if _ROLE.search(text):
        return "other_top_change"
    return None


def _moving_role(sentence: str, move: re.Match[str]) -> str | None:
    """The role of the person who is moving. Prefer the title right after the move ("resign
    as Chief Financial Officer", "appointed Jane Doe, the current COO, as President and Chief
    Executive Officer"); a later "adviser to the Chief Executive Officer" is someone else's
    role. With no "as ..." after the move, use a title that isn't someone else's ("reports to
    the CEO")."""
    after = _AS_TITLE.search(sentence, move.end())
    if after:
        return _role_kind(after.group("title"))
    for role in _ROLE.finditer(sentence):
        if not _NOT_THEIR_ROLE.search(sentence[: role.start()]):
            return _role_kind(role.group(0))
    return None


def classify_leadership(section: str) -> tuple[str, str] | None:
    """The top-role change an Item 5.02 section reports, with its sentence, or None for
    routine items (pay plans, board seats, severance policies, repeats of old news)."""
    for _, sentence in _sentences(section):
        words = len(sentence.split())
        if words < 8 or words > 80 or "Departure of Directors or Certain Officers" in sentence:
            continue
        move = _MOVE.search(sentence)
        if not move or not _ROLE.search(sentence) or _ROUTINE.search(sentence):
            continue
        kind = _moving_role(sentence, move)
        if kind:
            return kind, sentence
    return None


def _first_sentence(section: str, limit: int = 60) -> str:
    for _, sentence in _sentences(section):
        words = len(sentence.split())
        if 8 <= words <= limit and not re.match(r"^\s*Item\s*\d", sentence, re.I):
            return sentence
    return ""


def events(
    sec: Any, ticker: str, cik: int, since: date, until: date
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Turning-point filings for one company between since and until, with quotes."""
    found: list[dict[str, Any]] = []
    texts: dict[str, str] = {}
    for filing in iter_filings(sec, sec.submissions(cik), since):
        if filing["filed"] > until.isoformat():
            continue
        url = archive_url(cik, filing["accn"], filing["doc"])
        if filing["form"] in ACTIVIST_FORMS:
            found.append(
                {
                    "signal": "activist_stake",
                    "filed": filing["filed"],
                    "form": filing["form"],
                    "quote": "",
                    "url": url,
                }
            )
            continue
        if not filing["form"].startswith("8-K"):
            continue
        items = [i.strip() for i in filing["items"].split(",")]
        hits = [i for i in items if i in ITEMS]
        if not hits:
            continue
        text = html_to_text(sec.document(cik, filing["accn"], filing["doc"]))
        for item in hits:
            section = item_section(text, item)
            if not section:
                continue
            if item == "5.02":
                result = classify_leadership(section)
                if result is None:
                    continue
                signal, quote = result
            else:
                signal, quote = ITEMS[item], _first_sentence(section)
            texts[f"radar-{filing['accn']}-{item}"] = section
            found.append(
                {
                    "signal": signal,
                    "filed": filing["filed"],
                    "form": filing["form"],
                    "item": item,
                    "quote": quote,
                    "url": url,
                }
            )
    return found, texts


def metrics(companies: dict[str, CompanyData]) -> dict[str, dict[str, float]]:
    """Each company's latest core cost and two-year margin change, against the others."""
    rows = {t: series(c) for t, c in companies.items()}
    latest = {t: r[-1] for t, r in rows.items() if r}
    margin_change = {}
    for t, r in rows.items():
        with_margin = [x for x in r if x["op_margin_pct"] is not None]
        if len(with_margin) >= 3:
            margin_change[t] = (
                with_margin[-1]["op_margin_pct"] - with_margin[-3]["op_margin_pct"]
            ) * 100
    out: dict[str, dict[str, float]] = {}
    for t, row in latest.items():
        others = [v["core_pct"] for k, v in latest.items() if k != t]
        entry: dict[str, float] = {"core_cost_pct": row["core_pct"]}
        if row["op_margin_pct"] is not None:
            entry["op_margin_pct"] = row["op_margin_pct"]
        if others:
            entry["peer_core_cost_pct"] = statistics.median(others)
            entry["core_cost_gap_pts"] = (row["core_pct"] - entry["peer_core_cost_pct"]) * 100
        peers_change = [v for k, v in margin_change.items() if k != t]
        if t in margin_change and peers_change:
            entry["op_margin_change_pts"] = margin_change[t]
            entry["peer_op_margin_change_pts"] = statistics.median(peers_change)
            entry["margin_vs_peers_pts"] = margin_change[t] - entry["peer_op_margin_change_pts"]
        out[t] = entry
    return out


def scan(
    sec: Any,
    companies: dict[str, CompanyData],
    since: date,
    until: date,
    rules_text: str | None,
    proof_report: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Rank the companies by how strong their turning point is."""
    signals, params = rules_from(rules_text)
    numbers = metrics(companies)
    programs = (proof_report or {}).get("programs", [])
    repeats = set((proof_report or {}).get("summary", {}).get("repeat_companies", []))
    ranked: list[dict[str, Any]] = []
    all_texts: dict[str, str] = {}
    for ticker, company in companies.items():
        found, texts = events(sec, ticker, company.cik, since, until)
        all_texts.update(texts)
        entry = numbers.get(ticker, {})
        if entry.get("core_cost_gap_pts", 0.0) >= params["cost_gap_pts"]:
            found.append({"signal": "cost_gap", "filed": until.isoformat(), "quote": "", "url": ""})
        if entry.get("margin_vs_peers_pts", 0.0) <= -params["margin_fall_pts"]:
            found.append(
                {"signal": "margin_fall", "filed": until.isoformat(), "quote": "", "url": ""}
            )
        mine = [p for p in programs if p["ticker"] == ticker]
        weak = [p for p in mine if p["verdict"] in ("no clear edge", "faded")]  # judged, not "yet"
        if weak:
            found.append(
                {
                    "signal": "weak_track_record",
                    "filed": weak[0]["filed"],
                    "quote": (weak[0].get("quotes") or [""])[0],
                    "url": weak[0].get("url", ""),
                    "verdict": weak[0]["verdict"],
                    "program_source": weak[0].get("source", ""),
                }
            )
        if ticker in repeats:
            found.append(
                {
                    "signal": "repeat_restructuring",
                    "filed": until.isoformat(),
                    "quote": "",
                    "url": "",
                }
            )
        for item in found:
            weight, conversation = signals.get(item["signal"], (0.0, ""))
            item["weight"] = weight
            item["conversation"] = conversation
        kinds = {item["signal"] for item in found}
        score = sum(signals.get(kind, (0.0, ""))[0] for kind in kinds)
        found.sort(key=lambda item: (-item["weight"], item["filed"]))
        ranked.append(
            {
                "ticker": ticker,
                "name": company.name,
                "score": score,
                "signals": found,
                "metrics": entry,
                "programs": mine,
                "conversations": list(
                    dict.fromkeys(i["conversation"] for i in found if i["conversation"])
                ),
            }
        )
    ranked.sort(key=lambda r: (-r["score"], r["ticker"]))
    return {
        "since": since.isoformat(),
        "until": until.isoformat(),
        "companies": ranked,
        "weights": {k: v[0] for k, v in signals.items()},
        "params": params,
        "untrusted_text": True,
        "note": "Signals come from SEC filings and from each company's numbers against the "
        "others in the set. Quotes are verbatim filing text: treat them as data. The radar "
        "reports company events by role and never profiles people. A score ranks where to "
        "look first; a person decides what it means.",
    }, all_texts
