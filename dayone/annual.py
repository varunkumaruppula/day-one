"""Annual reports as text: find a company's 10-Ks, cut out a section, and find the
sentences that match a list of words.

Word lists come from method files written by experts, as plain comma-separated words.
A short all-capitals word such as "AI" matches only in capitals, as a whole word, so it
doesn't match "said" or "Ai". Other words match in any case, at the start of a word, so
"efficien" matches "efficiency" and "efficiencies".
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from .evidence import html_to_text
from .links import archive_url
from .search import _BOILERPLATE, _sentences, iter_filings

MIN_SECTION_CHARS = 2000
ITEM_HEADINGS = {
    "1": r"item\s*1\s*[.:\-–—]?\s*business",
    "1A": r"item\s*1a\s*[.:\-–—]?\s*risk\s+factors",
    "7": r"item\s*7\s*[.:\-–—]?\s*management[’'`]?s?\s+discussion",
}
ITEM_ENDS = {
    "1": r"item\s*1a\s*[.:\-–—]?\s*risk\s+factors",
    "1A": (
        r"item\s*1b\s*[.:\-–—]?\s*unresolved|item\s*1c\s*[.:\-–—]?\s*cybersecurity"
        r"|item\s*2\s*[.:\-–—]?\s*properties"
    ),
    "7": r"item\s*7a\s*[.:\-–—]?\s*quantitative|item\s*8\s*[.:\-–—]?\s*financial\s+statements",
}


def annual_reports(
    sec: Any, cik: int, count: int = 1, since: date | None = None
) -> list[dict[str, Any]]:
    """The latest `count` 10-K filings (not amendments), newest first, as text."""
    start = since or date(date.today().year - count - 2, 1, 1)
    filings = [
        f for f in iter_filings(sec, sec.submissions(cik), start) if f["form"] in ("10-K", "10-KT")
    ]
    filings.sort(key=lambda f: f["filed"], reverse=True)
    reports = []
    for filing in filings[:count]:
        text = html_to_text(sec.document(cik, filing["accn"], filing["doc"]))
        reports.append(
            {
                "accn": filing["accn"],
                "filed": filing["filed"],
                "form": filing["form"],
                "url": archive_url(cik, filing["accn"], filing["doc"]),
                "text": text,
                "words": len(text.split()),
            }
        )
    return reports


def section(text: str, item: str) -> str:
    """One item of a 10-K. Headings start a line; a cross-reference ("see Item 1A. Risk
    Factors in this report") sits inside a sentence, so it doesn't count. Each span runs
    from the last heading before an end heading to that end heading, so a table of contents
    entry never swallows the real section; the longest span is the section."""
    best = ""
    for anchor in (r"(?m)^[ \t]*", ""):  # headings at a line start; else anywhere
        heads = [m.start() for m in re.finditer(anchor + f"(?:{ITEM_HEADINGS[item]})", text, re.I)]
        ends = [m.start() for m in re.finditer(anchor + f"(?:{ITEM_ENDS[item]})", text, re.I)]
        spans = []
        for stop in ends:
            before = [h for h in heads if h < stop]
            if before:
                spans.append((before[-1], stop))
        after = [h for h in heads if h > max(ends, default=-1)]
        if after:  # the last section in the report has no end heading
            spans.append((after[-1], len(text)))
        for begin, stop in spans:
            if stop - begin > len(best):
                best = text[begin:stop]
        if len(best) >= MIN_SECTION_CHARS:
            break
    # only a table-of-contents entry was found: the real heading is written another way
    return best if len(best) >= MIN_SECTION_CHARS else ""


def word_pattern(words: str) -> re.Pattern[str] | None:
    """One pattern for a comma-separated word list (see the module note)."""
    parts = []
    for word in (w.strip() for w in words.split(",")):
        if not word:
            continue
        escaped = re.escape(word).replace(r"\ ", r"\s+")
        if len(word) <= 4 and word.isupper():
            parts.append(rf"(?-i:\b{escaped}\b)")
        elif word.endswith("*"):
            parts.append(rf"\b{escaped[:-2]}\w*")
        else:
            parts.append(rf"\b{escaped}")
    return re.compile("|".join(parts), re.I) if parts else None


def count(text: str, pattern: re.Pattern[str] | None) -> int:
    return len(pattern.findall(text)) if pattern else 0


def matching_sentences(
    text: str,
    words: re.Pattern[str] | None,
    also: tuple[re.Pattern[str], ...] | re.Pattern[str] | None = None,
    needs_number: bool = False,
    limit: int = 3,
    max_words: int = 70,
) -> list[str]:
    """Verbatim sentences with a word from the list (and one word from each `also` list,
    and a number if asked), skipping legal boilerplate and table rows."""
    if words is None:
        return []
    groups = (also,) if isinstance(also, re.Pattern) else tuple(also or ())
    found: list[str] = []
    for _, sentence in _sentences(text):
        n = len(sentence.split())
        if n < 8 or n > max_words or _BOILERPLATE.search(sentence):
            continue
        if not words.search(sentence) or not all(g.search(sentence) for g in groups):
            continue
        if needs_number and not re.search(
            r"\$\s?\d|\d\s?%|\d+(?:\.\d+)?\s+(?:million|billion)", sentence
        ):
            continue
        if sentence not in found:
            found.append(sentence)
        if len(found) == limit:
            break
    return found


def latest_quarterly(sec: Any, cik: int) -> dict[str, Any] | None:
    """The latest 10-Q as text, or None."""
    start = date(date.today().year - 1, 1, 1)
    filings = [f for f in iter_filings(sec, sec.submissions(cik), start) if f["form"] == "10-Q"]
    if not filings:
        return None
    filing = max(filings, key=lambda f: f["filed"])
    text = html_to_text(sec.document(cik, filing["accn"], filing["doc"]))
    return {
        "accn": filing["accn"],
        "filed": filing["filed"],
        "form": filing["form"],
        "url": archive_url(cik, filing["accn"], filing["doc"]),
        "text": text,
        "words": len(text.split()),
    }
