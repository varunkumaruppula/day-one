"""Links to source filings on sec.gov, so every number can be traced in one click."""

from __future__ import annotations

INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/{accn}-index.htm"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/{doc}"


def filing_index_url(cik: int, accn: str) -> str:
    return INDEX_URL.format(cik=cik, accn_nodash=accn.replace("-", ""), accn=accn)


def archive_url(cik: int, accn: str, doc: str) -> str:
    return ARCHIVE_URL.format(cik=cik, accn_nodash=accn.replace("-", ""), doc=doc)
