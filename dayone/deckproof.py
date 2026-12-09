"""Deck Proof: check every number in a slide deck before it goes to a client.

Four checks, all plain arithmetic, no AI:

1. Totals: a "Total" row or column in a table must equal the sum of the lines above it;
   a pie chart must add up to 100%.
2. Growth: "grew 12% from $1,000M to $1,150M" must match the two numbers (here it's 15%).
3. Same number, two slides: "Revenue 2025" can't be $1,150M on one slide and $1,200M on
   another.
4. Against a source: numbers must match a Day-One run (or a source table), and a slide
   with numbers needs a "Source:" line.

Rounding is allowed: a number written with one decimal may be off by half of that decimal.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_DECK_BYTES = 50_000_000
SCALES = {
    "thousand": 1e3,
    "k": 1e3,
    "million": 1e6,
    "m": 1e6,
    "mm": 1e6,
    "bn": 1e9,
    "billion": 1e9,
    "b": 1e9,
}
NUM = re.compile(
    r"(?P<neg>(?<![\w)$])[-−(])?\s?(?P<cur>\$)?\s?"
    r"(?P<val>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?:\s?(?P<scale>billion|million|thousand|bn|mm|[bmk])(?![a-z]))?"
    r"\s?(?P<unit>%|pts?\b|points?\b|percentage points?\b|x\b)?\)?",
    re.I,
)
YEAR = re.compile(r"\b(?:FY\s?)?((?:19|20)\d{2})\b")
METRICS = (
    "gross margin",
    "operating margin",
    "ebitda margin",
    "net margin",
    "operating income",
    "net income",
    "free cash flow",
    "ebitda",
    "revenue",
    "sales",
    "headcount",
    "employees",
    "sg&a",
    "r&d",
    "g&a",
    "s&m",
    "opex",
    "capex",
    "core cost",
    "cost of revenue",
    "savings",
    "margin",
    "cost",
    "eps",
    "cash",
)
GROWTH = re.compile(
    r"(?P<verb>grew|increased|rose|up|declined|decreased|fell|down|dropped)\s+(?:by\s+)?"
    r"(?P<pct>\d+(?:\.\d+)?)\s?%\s+(?:from\s+)?(?P<a>\$?\s?[\d.,]+\s?(?:billion|million|bn|[bmk])?)"
    r"(?:\s+in\s+(?:FY\s?)?(?P<y1>\d{4}))?\s+to\s+(?P<b>\$?\s?[\d.,]+\s?(?:billion|million|bn|[bmk])?)",
    re.I,
)
CAGR = re.compile(
    r"(?P<pct>\d+(?:\.\d+)?)\s?%\s+CAGR[^.]*?from\s+(?P<a>\$?\s?[\d.,]+\s?(?:billion|million|bn|[bmk])?)"
    r"\s+in\s+(?P<y1>\d{4})\s+to\s+(?P<b>\$?\s?[\d.,]+\s?(?:billion|million|bn|[bmk])?)\s+in\s+(?P<y2>\d{4})",
    re.I,
)
SOURCE_LINE = re.compile(r"\bsources?\s*:", re.I)


@dataclass
class Number:
    slide: int
    value: float  # dollars for money, percent points for %, as written otherwise
    kind: str  # "usd", "pct", "pts", "x" or "plain"
    text: str
    tolerance: float
    metric: str = ""
    year: str = ""
    where: str = "text"


@dataclass
class Slide:
    number: int
    texts: list[str] = field(default_factory=list)
    tables: list[list[list[str]]] = field(default_factory=list)
    pies: list[tuple[str, list[float]]] = field(default_factory=list)

    @property
    def all_text(self) -> str:
        cells = [" ".join(row) for table in self.tables for row in table]
        return "\n".join(self.texts + cells)


def read_deck(path: Path) -> list[Slide]:
    """Text boxes, tables and pie charts of every slide."""
    from pptx import Presentation
    from pptx.enum.chart import XL_CHART_TYPE

    if path.suffix.lower() != ".pptx":
        raise ValueError("Deck Proof reads .pptx files")
    if path.stat().st_size > MAX_DECK_BYTES:
        raise ValueError("deck is too large to check in one go")
    slides = []
    pie_types = {XL_CHART_TYPE.PIE, XL_CHART_TYPE.PIE_EXPLODED, XL_CHART_TYPE.DOUGHNUT}
    for index, source in enumerate(Presentation(str(path)).slides, start=1):
        slide = Slide(index)
        slide_title = source.shapes.title.text if source.shapes.title is not None else ""
        for shape in source.shapes:
            if shape.has_text_frame:
                slide.texts += [p.text for p in shape.text_frame.paragraphs if p.text.strip()]
            if getattr(shape, "has_table", False) and shape.has_table:
                slide.tables.append(
                    [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                )
            if getattr(shape, "has_chart", False) and shape.has_chart:
                chart = shape.chart
                if chart.chart_type in pie_types:
                    for series in chart.plots[0].series:
                        title = chart.chart_title.text_frame.text if chart.has_title else ""
                        slide.pies.append(
                            (title or slide_title, [float(v or 0) for v in series.values])
                        )
        slides.append(slide)
    return slides


def parse_number(match: re.Match[str]) -> tuple[float, str, float] | None:
    """(value, kind, rounding tolerance) for one written number, or None for a year."""
    raw = match.group("val")
    value = float(raw.replace(",", ""))
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    unit = (match.group("unit") or "").lower()
    scale_word = (match.group("scale") or "").lower()
    if not match.group("cur") and not unit and not scale_word and decimals == 0:
        if 1990 <= value <= 2100 and "," not in raw:
            return None  # a year, not an amount
    tolerance = 0.5 * 10 ** (-decimals)
    if match.group("cur") or scale_word:
        scale = SCALES.get(scale_word, 1.0)
        value, tolerance, kind = value * scale, tolerance * scale, "usd"
    elif unit == "%":
        kind = "pct"
    elif unit.startswith(("pt", "point", "percentage")):
        kind = "pts"
    elif unit == "x":
        kind = "x"
    else:
        kind = "plain"
    neg = match.group("neg")
    if neg in ("-", "−") or (neg == "(" and match.group(0).rstrip().endswith(")")):
        value = -value  # "-5%" or an accounting "(5.0)"
    return value, kind, tolerance


def _metric_and_year(sentence: str, start: int, end: int) -> tuple[str, str]:
    """The metric named closest before a number ("operating margin", not just "margin"),
    and its year: right after the number ("$1.2B in 2025"), else the last one before it."""
    before = sentence[:start].lower()
    metric, best = "", (-1, 0)
    for name in METRICS:
        at = before.rfind(name)
        if at >= 0 and (at + len(name), len(name)) > best:
            best, metric = (at + len(name), len(name)), name
    near = YEAR.search(sentence[end : end + 12])
    if near:
        return metric, near.group(1)
    earlier = YEAR.findall(sentence[:start])
    return metric, earlier[-1] if earlier else ""


def numbers_in(slide: Slide) -> list[Number]:
    found: list[Number] = []
    for text in slide.texts:
        for sentence in re.split(r"(?<=[.;!?])\s+", text):
            for match in NUM.finditer(sentence):
                parsed = parse_number(match)
                if parsed is None or match.group(0).strip() in ("", "-"):
                    continue
                value, kind, tol = parsed
                metric, year = _metric_and_year(sentence, match.start(), match.end())
                found.append(
                    Number(slide.number, value, kind, match.group(0).strip(), tol, metric, year)
                )
    for table in slide.tables:
        if not table:
            continue
        header = table[0]
        unit_scale = table_scale(table, slide)
        for row in table[1:]:
            for col, cell in enumerate(row[1:], start=1):
                cell_match = NUM.fullmatch(cell.strip())
                parsed = parse_number(cell_match) if cell_match else None
                if parsed is None:
                    continue
                value, kind, tol = parsed
                if kind == "plain" and unit_scale:
                    value, tol, kind = value * unit_scale, tol * unit_scale, "usd"
                label = row[0].lower()
                metric = next((m for m in METRICS if m in label), label.strip())
                year_match = YEAR.search(header[col]) if col < len(header) else None
                found.append(
                    Number(
                        slide.number,
                        value,
                        kind,
                        cell,
                        tol,
                        metric,
                        year_match.group(1) if year_match else "",
                        "table",
                    )
                )
    return found


TABLE_UNITS = re.compile(
    r"\$\s?(?P<a>[mb])\b|\(\$\s?(?P<b>millions|billions|thousands)\)"
    r"|\$\s?in\s+(?P<c>millions|billions|thousands)",
    re.I,
)


def table_scale(table: list[list[str]], slide: Slide) -> float:
    """A table says "$M" or "($ millions)" in its header, or the slide does: plain
    numbers in it are dollars at that scale."""
    words = " ".join(table[0] + [row[0] for row in table] + slide.texts[:2])
    match = TABLE_UNITS.search(words)
    if not match:
        return 0.0
    unit = (match.group("a") or match.group("b") or match.group("c")).lower()
    return {"m": 1e6, "b": 1e9, "millions": 1e6, "billions": 1e9, "thousands": 1e3}[unit]


def _amount(text: str) -> tuple[float, float] | None:
    match = NUM.search(text)
    parsed = parse_number(match) if match else None
    return (parsed[0], parsed[2]) if parsed else None


def check_totals(slide: Slide) -> list[dict[str, Any]]:
    problems = []
    for table in slide.tables:
        values = [[_cell(c) for c in row] for row in table]
        for r, row in enumerate(table):
            if r == 0 or not re.match(r"\s*total\b", row[0], re.I):
                continue
            lines = [
                values[i]
                for i in range(1, r)
                if not re.match(r"\s*(sub)?total\b", table[i][0], re.I)
            ]
            for c in range(1, len(row)):
                total, parts = values[r][c], [line[c] for line in lines if c < len(line)]
                if total is None or not parts or any(p is None for p in parts):
                    continue
                expected = sum(p[0] for p in parts if p)
                slack = total[1] + sum(p[1] for p in parts if p)
                if abs(total[0] - expected) > slack:
                    problems.append(
                        _problem(
                            slide.number,
                            "total",
                            row[c],
                            f"'{row[0]}' in column '{table[0][c]}' is {row[c]}, but the lines "
                            f"above add up to {_fmt(expected, row[c])}",
                        )
                    )
    for title, series in slide.pies:
        added = sum(series)
        scale = 100.0 if added > 1.5 else 1.0
        if abs(added - scale) > 0.01 * scale:
            problems.append(
                _problem(
                    slide.number,
                    "total",
                    title or "pie chart",
                    f"the pie chart adds up to {added / scale:.1%}, not 100%",
                )
            )
    return problems


def _cell(text: str) -> tuple[float, float] | None:
    match = NUM.fullmatch(text.strip())
    parsed = parse_number(match) if match else None
    return (parsed[0], parsed[2]) if parsed else None


def check_growth(slide: Slide) -> list[dict[str, Any]]:
    problems = []
    for text in slide.texts:
        for match in GROWTH.finditer(text):
            a, b = _amount(match.group("a")), _amount(match.group("b"))
            if not a or not b or a[0] == 0:
                continue
            actual = (b[0] / a[0] - 1) * 100
            written = float(match.group("pct"))
            if match.group("verb").lower() in ("declined", "decreased", "fell", "down", "dropped"):
                written = -written
            decimals = len(match.group("pct").split(".")[1]) if "." in match.group("pct") else 0
            slack = 0.5 * 10 ** (-decimals) + abs(actual) * (a[1] / a[0] + b[1] / b[0])
            if abs(actual - written) > slack:
                problems.append(
                    _problem(
                        slide.number,
                        "growth",
                        match.group(0),
                        f"from {match.group('a').strip()} to {match.group('b').strip()} is "
                        f"{actual:+.1f}%, not {written:+.1f}%",
                    )
                )
        for match in CAGR.finditer(text):
            a, b = _amount(match.group("a")), _amount(match.group("b"))
            years = int(match.group("y2")) - int(match.group("y1"))
            if not a or not b or a[0] <= 0 or years <= 0:
                continue
            actual = ((b[0] / a[0]) ** (1 / years) - 1) * 100
            if abs(actual - float(match.group("pct"))) > 0.5:
                problems.append(
                    _problem(
                        slide.number,
                        "growth",
                        match.group(0),
                        f"a {years}-year CAGR from {match.group('a').strip()} to "
                        f"{match.group('b').strip()} is {actual:.1f}%, not {match.group('pct')}%",
                    )
                )
    return problems


def check_consistency(numbers: list[Number]) -> list[dict[str, Any]]:
    """The same metric and year can't have two different values on two slides."""
    problems = []
    seen: dict[tuple[str, str, str], Number] = {}
    for number in numbers:
        if not number.metric or number.kind not in ("usd", "pct"):
            continue
        key = (number.metric, number.year, number.kind)
        first = seen.get(key)
        if first is None:
            seen[key] = number
            continue
        if first.slide == number.slide:
            continue
        if abs(first.value - number.value) > first.tolerance + number.tolerance:
            label = f"{number.metric} {number.year}".strip()
            problems.append(
                _problem(
                    number.slide,
                    "consistency",
                    number.text,
                    f"{label} is {number.text} here but {first.text} on slide {first.slide}",
                )
            )
    return problems


def check_sources(slides: list[Slide], numbers: list[Number]) -> list[dict[str, Any]]:
    with_numbers = {n.slide for n in numbers if n.kind in ("usd", "pct", "pts")}
    return [
        _problem(
            s.number,
            "source",
            "",
            "this slide has numbers but no 'Source:' line",
            severity="warning",
        )
        for s in slides
        if s.number in with_numbers and not SOURCE_LINE.search(s.all_text)
    ]


def load_sources(path: Path) -> list[dict[str, Any]]:
    """A source table: metric, year, value, unit (usd in dollars, pct in percent)."""
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return [
        {
            "metric": r["metric"].strip().lower(),
            "year": r.get("year", "").strip(),
            "value": float(r["value"]),
            "unit": r.get("unit", "usd").strip(),
        }
        for r in rows
    ]


def check_against_table(numbers: list[Number], sources: list[dict[str, Any]]) -> list[dict]:
    problems = []
    for number in numbers:
        for row in sources:
            if (row["metric"], row["year"], row["unit"]) != (
                number.metric,
                number.year,
                number.kind,
            ):
                continue
            if abs(row["value"] - number.value) > number.tolerance + abs(row["value"]) * 1e-9:
                problems.append(
                    _problem(
                        number.slide,
                        "source",
                        number.text,
                        f"the source says {number.metric} {number.year} is "
                        f"{_fmt(row['value'], number.text)}",
                    )
                )
    return problems


def check_deck(
    path: Path,
    run: dict[str, Any] | None = None,
    corpus: str = "",
    sources: list[dict[str, Any]] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Every problem Deck Proof finds in a deck, slide by slide."""
    slides = read_deck(path)
    numbers = [n for s in slides for n in numbers_in(s)]
    problems: list[dict[str, Any]] = []
    for slide in slides:
        problems += check_totals(slide)
        problems += check_growth(slide)
    problems += check_consistency(numbers)
    problems += check_sources(slides, numbers)
    if sources:
        problems += check_against_table(numbers, sources)
    if run is not None:
        from .verify import check_draft

        if not any("draft for consultant review" in s.all_text.lower() for s in slides):
            problems.append(
                _problem(
                    0,
                    "label",
                    "",
                    'no slide says "Draft for consultant review. Not investment advice."',
                    severity="warning",
                )
            )
        for slide in slides:
            checked = check_draft(run, slide.all_text, corpus, extra)
            for p in checked["problems"]:
                problems.append(_problem(slide.number, "source", p["text"], p["detail"]))
    problems.sort(key=lambda p: (p["slide"], p["check"]))
    errors = [p for p in problems if p["severity"] == "error"]
    return {
        "deck": path.name,
        "slides": len(slides),
        "numbers_checked": len(numbers),
        "passed": not errors,
        "errors": len(errors),
        "warnings": len(problems) - len(errors),
        "problems": problems,
        "note": "Deck Proof checks arithmetic and consistency. It can't tell whether a "
        "number is the right one to show; a person decides that.",
    }


def _problem(slide: int, check: str, text: str, detail: str, severity: str = "error") -> dict:
    return {"slide": slide, "check": check, "severity": severity, "text": text, "detail": detail}


def _fmt(value: float, like: str) -> str:
    """Write a number the way the deck wrote a similar one."""
    match = NUM.search(like)
    scale_word = (match.group("scale") or "").lower() if match else ""
    if "$" in like or scale_word:
        scale = SCALES.get(scale_word, 1.0)
        unit = match.group("scale") if match and match.group("scale") else ""
        return f"${value / scale:,.{_decimals(like)}f}{unit}"
    if "%" in like:
        return f"{value:.{_decimals(like)}f}%"
    return f"{value:,.{_decimals(like)}f}"


def _decimals(text: str) -> int:
    match = NUM.search(text)
    raw = match.group("val") if match else ""
    return len(raw.split(".")[1]) if "." in raw else 0
