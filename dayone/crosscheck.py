"""Second-source check: find every number a run used inside the filed 10-K itself.

The benchmark reads numbers from the SEC's companyfacts API, which collects the tagged
numbers from every filing. This module goes back to the filing: it opens the 10-K document
each number came from, finds the same tag for the same period in the document's inline
XBRL (the hidden tags on the printed tables), and compares the values. It also returns what
a person sees on the page (the number as printed, its scale and the label of its table
row), so a spot check takes seconds instead of minutes.

This confirms the tool read the filing correctly. It does not check whether the company's
own numbers are right; that is the auditors' job.
"""

from __future__ import annotations

import html
import random
import re
from typing import Any

from .links import archive_url

_ATTR = re.compile(r"([\w:.-]+)\s*=\s*(\"[^\"]*\"|'[^']*')")
_CONTEXT = re.compile(r"<(?:xbrli:)?context\b([^>]*)>(.*?)</(?:xbrli:)?context>", re.S | re.I)
_NONFRACTION = re.compile(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", re.S | re.I)
_DIMENSIONS = re.compile(r"segment|explicitMember|typedMember", re.I)
_TAGS = re.compile(r"<[^>]+>")
_LETTERS = re.compile(r"[A-Za-z]{2,}")
SCALE_WORDS = {0: "dollars", 3: "thousands", 6: "millions", 9: "billions"}


def _attrs(raw: str) -> dict[str, str]:
    return {key.lower(): value[1:-1] for key, value in _ATTR.findall(raw)}


def _text(fragment: str) -> str:
    return " ".join(html.unescape(_TAGS.sub(" ", fragment)).split())


def contexts(doc: str) -> dict[str, tuple[str | None, str]]:
    """Context id -> (start, end) for whole-company contexts (no dimensions).

    Contexts with dimensions describe a slice of the company, such as one segment or
    one product line, so they are skipped: the benchmark uses whole-company numbers.
    """
    found: dict[str, tuple[str | None, str]] = {}
    for raw, body in _CONTEXT.findall(doc):
        context_id = _attrs(raw).get("id")
        if not context_id or _DIMENSIONS.search(body):
            continue
        start = re.search(r"<(?:xbrli:)?startDate>\s*([\d-]+)", body, re.I)
        end = re.search(r"<(?:xbrli:)?endDate>\s*([\d-]+)", body, re.I)
        instant = re.search(r"<(?:xbrli:)?instant>\s*([\d-]+)", body, re.I)
        if start and end:
            found[context_id] = (start.group(1), end.group(1))
        elif instant:
            found[context_id] = (None, instant.group(1))
    return found


def _value(attrs: dict[str, str], shown: str) -> float:
    """The number a tag stands for: the printed digits times 10^scale, with its sign."""
    digits = re.sub(r"[^\d.]", "", shown)
    number = 0.0 if "zero" in attrs.get("format", "") or not digits else float(digits)
    number *= 10 ** int(attrs.get("scale", "0") or 0)
    return -number if attrs.get("sign") == "-" else number


def tagged_numbers(doc: str) -> list[dict[str, Any]]:
    """Every whole-company tagged number in an inline XBRL document."""
    periods = contexts(doc)
    found: list[dict[str, Any]] = []
    for match in _NONFRACTION.finditer(doc):
        attrs = _attrs(match.group(1))
        name = attrs.get("name", "")
        period = periods.get(attrs.get("contextref", ""))
        if not name or period is None:
            continue
        shown = _text(match.group(2))
        try:
            value = _value(attrs, shown)
        except ValueError:
            continue
        found.append(
            {
                "tag": name.split(":")[-1],
                "start": period[0],
                "end": period[1],
                "value": value,
                "shown": shown,
                "scale": int(attrs.get("scale", "0") or 0),
                "decimals": attrs.get("decimals", ""),
                "pos": match.start(),
            }
        )
    return found


def row_label(doc: str, pos: int) -> str:
    """The label of the table row holding the number at pos, like "Product development"."""
    row = doc.rfind("<tr", 0, pos)
    if row < 0 or pos - row > 50_000:
        return ""
    for cell in re.split(r"<t[dh]\b", doc[row:pos], flags=re.I)[1:]:
        text = _text("<x " + cell)
        if _LETTERS.search(text):
            return text
    return ""


def _tolerance(decimals: str) -> float:
    if decimals.upper() == "INF" or not decimals.lstrip("-").isdigit():
        return 0.5
    return 0.5 * 10 ** (-int(decimals))


def check_fact(fact: dict[str, Any], found: list[dict[str, Any]], doc: str) -> dict[str, Any]:
    """Compare one number from the run with the same tag and period in the document."""
    same = [
        item
        for item in found
        if item["tag"] == fact["tag"]
        and item["end"] == fact["end"]
        and item["start"] == fact.get("start")
    ]
    if not same:
        return {"status": "not_found"}
    for item in same:
        if abs(item["value"] - fact["value"]) <= _tolerance(item["decimals"]):
            return {
                "status": "match",
                "shown": item["shown"],
                "scale": SCALE_WORDS.get(item["scale"], f"10^{item['scale']}"),
                "label": row_label(doc, item["pos"]),
            }
    first = same[0]
    return {
        "status": "different",
        "shown": first["shown"],
        "scale": SCALE_WORDS.get(first["scale"], f"10^{first['scale']}"),
        "label": row_label(doc, first["pos"]),
        "found_value": first["value"],
    }


def run_facts(result: dict[str, Any]) -> list[tuple[str, str, str, dict[str, Any]]]:
    """(ticker, period end, line, fact) for every number a run used, in a stable order.

    The order matches the audit command, so the same seed samples the same rows.
    """
    return [
        (ticker, period["end"], key, fact)
        for ticker in [result["target"], *result["peers"]]
        for period in result["companies"][ticker]["periods"]
        for key, fact in period["sources"].items()
    ]


class _Documents:
    """Finds and caches each filing's primary document and its tagged numbers."""

    def __init__(self, sec: Any) -> None:
        self.sec = sec
        self.names: dict[int, dict[str, str]] = {}
        self.parsed: dict[str, tuple[str, list[dict[str, Any]]]] = {}

    def _primary(self, cik: int, accn: str) -> str:
        names = self.names.get(cik)
        if names is None:
            submissions = self.sec.submissions(cik)
            recent = submissions["filings"]["recent"]
            names = dict(zip(recent["accessionNumber"], recent["primaryDocument"], strict=False))
            self.names[cik] = names
            if accn not in names:
                for page in submissions["filings"].get("files", []):
                    older = self.sec.get_json(f"https://data.sec.gov/submissions/{page['name']}")
                    names.update(
                        zip(older["accessionNumber"], older["primaryDocument"], strict=False)
                    )
        return names[accn]

    def get(self, cik: int, accn: str) -> tuple[str, str, list[dict[str, Any]]]:
        name = self._primary(cik, accn)
        if accn not in self.parsed:
            doc = self.sec.document(cik, accn, name)
            self.parsed[accn] = (doc, tagged_numbers(doc))
        doc, found = self.parsed[accn]
        return name, doc, found


def crosscheck(
    sec: Any, result: dict[str, Any], sample: int | None = None, seed: int = 7
) -> dict[str, Any]:
    """Check a run's numbers (all of them, or a random sample) against the filed 10-Ks."""
    facts = run_facts(result)
    if sample is not None:
        facts = random.Random(seed).sample(facts, min(sample, len(facts)))
    documents = _Documents(sec)
    rows: list[dict[str, Any]] = []
    for ticker, end, key, fact in facts:
        cik = int(result["companies"][ticker]["cik"])
        row = {
            "company": ticker,
            "line": key,
            "period_end": end,
            "xbrl_tag": fact["tag"],
            "value_usd": fact["value"],
            "accession": fact["accn"],
        }
        try:
            name, doc, found = documents.get(cik, fact["accn"])
        except Exception as error:  # a missing filing is a result, not a crash
            rows.append({**row, "status": "no_document", "detail": str(error)[:200]})
            continue
        url = archive_url(cik, fact["accn"], name)
        viewer = url.replace("https://www.sec.gov/", "https://www.sec.gov/ix?doc=/")
        rows.append({**row, **check_fact(fact, found, doc), "document": url, "viewer": viewer})
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "run_id": result["meta"]["run_id"],
        "checked": len(rows),
        "documents": len(documents.parsed),
        "counts": counts,
        "rows": rows,
    }
