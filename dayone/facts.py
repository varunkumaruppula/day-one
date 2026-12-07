"""Pick one annual value per fiscal period from the SEC companyfacts JSON.

Each rule below handles a real trap in XBRL data:

1. One 10-K reports three years of numbers. A fact's ``fy`` field is the fiscal year of
   the *filing*, not of the number, so a period is identified by its ``end`` date, never
   by ``fy``.
2. 10-K filings also contain quarterly numbers. Only durations of 350-380 days count as
   annual (52- and 53-week fiscal years are 364 and 371 days long).
3. Numbers get restated. For each period, the value from the latest filing wins.
4. For a point-in-time view (backtests), facts filed after ``as_of`` are ignored.
5. Companies switch tags over time (for example after the 2018 revenue standard), so a
   bucket takes, period by period, the first tag in preference order that has a value.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

ANNUAL_FORMS = frozenset({"10-K", "10-K/A", "10-KT", "10-KT/A"})
MIN_ANNUAL_DAYS, MAX_ANNUAL_DAYS = 350, 380


@dataclass(frozen=True)
class Fact:
    tag: str
    value: float
    start: date
    end: date
    accn: str
    form: str
    filed: date

    def to_dict(self) -> dict[str, Any]:
        return {
            "tag": self.tag,
            "value": self.value,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "accn": self.accn,
            "form": self.form,
            "filed": self.filed.isoformat(),
        }


def annual_facts(
    companyfacts: dict[str, Any],
    tag: str,
    as_of: date | None = None,
    taxonomy: str = "us-gaap",
) -> dict[date, Fact]:
    """Annual USD values of one tag, keyed by period end date (latest filing wins)."""
    entries = (
        companyfacts.get("facts", {}).get(taxonomy, {}).get(tag, {}).get("units", {}).get("USD", [])
    )
    best: dict[date, Fact] = {}
    for entry in entries:
        if entry.get("form") not in ANNUAL_FORMS or "start" not in entry:
            continue
        start, end = date.fromisoformat(entry["start"]), date.fromisoformat(entry["end"])
        if not MIN_ANNUAL_DAYS <= (end - start).days <= MAX_ANNUAL_DAYS:
            continue
        filed = date.fromisoformat(entry["filed"])
        if as_of is not None and filed > as_of:
            continue
        fact = Fact(tag, float(entry["val"]), start, end, entry["accn"], entry["form"], filed)
        current = best.get(end)
        if current is None or (fact.filed, fact.accn) > (current.filed, current.accn):
            best[end] = fact
    return best


def bucket_series(
    companyfacts: dict[str, Any], tags: list[str], as_of: date | None = None
) -> dict[date, Fact]:
    """Per period, the value from the first tag (in preference order) that has one."""
    series: dict[date, Fact] = {}
    for tag in tags:
        for end, fact in annual_facts(companyfacts, tag, as_of).items():
            series.setdefault(end, fact)
    return series


def reporting_taxonomies(companyfacts: dict[str, Any]) -> set[str]:
    """Which taxonomies a filer uses: 'us-gaap', 'ifrs-full', 'dei', ..."""
    return set(companyfacts.get("facts", {}).keys())
