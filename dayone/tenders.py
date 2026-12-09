"""Public-sector opportunity scout: find government consulting tenders that fit an offer
and draft the requirements checklist.

Live mode reads SAM.gov's public opportunities API; the key comes from the SAM_API_KEY
environment variable and is never written anywhere. File mode reads a saved response in
the same format (the example is made up). Small-business set-asides are skipped, because
a large firm can't bid on them.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .annual import word_pattern
from .method import parse_tables

SAM_URL = "https://api.sam.gov/opportunities/v2/search"
DEFAULTS = {"min_days_to_respond": 14.0}


def rules_from(text: str | None) -> tuple[dict[str, str], dict[str, float]]:
    words: dict[str, str] = {}
    params = dict(DEFAULTS)
    for table in parse_tables(text or ""):
        for row in table:
            if row.get("Key") and row.get("Words"):
                words[row["Key"].strip()] = row["Words"]
            name, value = row.get("Parameter", "").strip(), row.get("Value", "").strip()
            if name in params and value:
                params[name] = float(value)
    return words, params


def fetch_live(naics: list[str], days: int = 14, limit: int = 100) -> dict[str, Any]:
    """Opportunities posted in the last `days` days for these NAICS codes."""
    key = os.environ.get("SAM_API_KEY")
    if not key:
        raise ValueError("set SAM_API_KEY (from sam.gov) to search live, or pass a saved file")
    today = date.today()
    found: list[dict[str, Any]] = []
    for code in naics:
        query = urllib.parse.urlencode(
            {
                "api_key": key,
                "limit": limit,
                "ncode": code,
                "postedFrom": (today - timedelta(days=days)).strftime("%m/%d/%Y"),
                "postedTo": today.strftime("%m/%d/%Y"),
            }
        )
        with urllib.request.urlopen(f"{SAM_URL}?{query}", timeout=30) as response:  # noqa: S310
            found += json.loads(response.read()).get("opportunitiesData", [])
    return {"opportunitiesData": found, "live": True}


def _deadline(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def scout(data: dict[str, Any], method_text: str | None, today: date) -> dict[str, Any]:
    words, params = rules_from(method_text)
    naics = {c.strip() for c in words.get("naics", "").split(",") if c.strip()}
    excluded = {c.strip() for c in words.get("excluded_set_asides", "").split(",") if c.strip()}
    offer = word_pattern(words.get("offer", ""))
    requirement = word_pattern(words.get("requirement_words", ""))
    fits, skipped = [], []
    for opp in data.get("opportunitiesData", []):
        title = opp.get("title", "")
        text = f"{title}. {opp.get('description') or ''}"
        deadline = _deadline(opp.get("responseDeadLine"))
        days_left = (deadline - today).days if deadline else None
        reason = ""
        if opp.get("typeOfSetAside") in excluded:
            reason = f"set aside: {opp.get('typeOfSetAsideDescription') or opp['typeOfSetAside']}"
        elif opp.get("naicsCode") not in naics:
            reason = f"NAICS {opp.get('naicsCode')} is outside the offer"
        elif days_left is not None and days_left < params["min_days_to_respond"]:
            reason = f"{days_left} days to respond"
        hits = sorted({m.group(0).lower() for m in offer.finditer(text)}) if offer else []
        if not reason and not hits:
            reason = "no offer words in the title or description"
        entry = {
            "notice_id": opp.get("noticeId"),
            "title": title,
            "agency": opp.get("fullParentPathName", ""),
            "type": opp.get("type", ""),
            "naics": opp.get("naicsCode"),
            "deadline": deadline.isoformat() if deadline else "",
            "days_left": days_left,
            "link": opp.get("uiLink", ""),
        }
        if reason:
            skipped.append({**entry, "reason": reason})
            continue
        description = opp.get("description") or ""
        checklist = [
            s.strip()
            for s in re.split(r"(?<=[.;])\s+", description)
            if requirement is not None and requirement.search(s) and len(s.split()) >= 4
        ]
        fits.append(
            {
                **entry,
                "offer_words": hits,
                "fit": len(hits) + (1 if opp.get("type") == "Solicitation" else 0),
                "checklist": checklist,
            }
        )
    fits.sort(key=lambda f: (-f["fit"], f["days_left"] if f["days_left"] is not None else 999))
    return {
        "as_of": today.isoformat(),
        "made_up": bool(data.get("made_up")),
        "label": data.get("made_up", ""),
        "fits": fits,
        "skipped": skipped,
        "note": "Fit = offer words found, plus one for a formal solicitation. The checklist is "
        "the notice's own sentences about what to submit and how it is judged; read the full "
        "notice before bidding.",
    }


def load_file(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if "opportunitiesData" not in data:
        raise ValueError("not a SAM.gov opportunities response (no opportunitiesData)")
    return data
