"""Snapshot trimmed real SEC data into tests/fixtures so tests run offline.

Keeps only the taxonomy's tags and annual-report facts, so the files stay small.
    uv run python scripts/make_fixtures.py ADBE CRM NOW WDAY INTU ADSK HUBS DDOG
"""

import json
import sys
from pathlib import Path

from dayone.facts import ANNUAL_FORMS
from dayone.method import load_method
from dayone.sec import SecClient

ROOT = Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def main(tickers: list[str]) -> None:
    sec, method = SecClient(), load_method()
    tags = {t for b in method.buckets.values() for t in b.tags}
    index = sec.tickers()
    lookup = {}
    for ticker in tickers:
        cik = index[ticker]["cik"]
        lookup[ticker] = {"cik": cik, "title": index[ticker]["title"]}
        facts = sec.companyfacts(cik)
        trimmed = {"cik": cik, "entityName": facts.get("entityName"), "facts": {"us-gaap": {}}}
        for tag, body in facts["facts"].get("us-gaap", {}).items():
            if tag in tags:
                usd = [
                    e for e in body.get("units", {}).get("USD", []) if e.get("form") in ANNUAL_FORMS
                ]
                trimmed["facts"]["us-gaap"][tag] = {"units": {"USD": usd}}
        (ROOT / "companyfacts" / f"{ticker}.json").write_text(json.dumps(trimmed), encoding="utf-8")
        subs = sec.submissions(cik)
        recent = subs["filings"]["recent"]
        keep = [i for i, form in enumerate(recent["form"]) if form == "10-K"][:6]
        small = {
            k: subs.get(k)
            for k in ("cik", "name", "sic", "sicDescription", "fiscalYearEnd", "tickers")
        }
        small["filings"] = {
            "recent": {
                k: [recent[k][i] for i in keep]
                for k in ("form", "accessionNumber", "primaryDocument", "filingDate", "reportDate")
            },
            "files": [],
        }
        (ROOT / "submissions" / f"{ticker}.json").write_text(json.dumps(small), encoding="utf-8")
    (ROOT / "tickers.json").write_text(json.dumps(lookup, indent=1), encoding="utf-8")
    print(f"wrote fixtures for {len(tickers)} companies")


if __name__ == "__main__":
    main(sys.argv[1:])
