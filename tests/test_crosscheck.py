"""The automatic hand check, on a small made-up inline XBRL filing."""

from typing import Any

from dayone.crosscheck import check_fact, contexts, crosscheck, row_label, tagged_numbers

DOC = """<html><body>
<div style="display:none"><ix:header><ix:resources>
<xbrli:context id="c-1"><xbrli:entity><xbrli:identifier>0000000001</xbrli:identifier>
</xbrli:entity><xbrli:period><xbrli:startDate>2025-01-01</xbrli:startDate>
<xbrli:endDate>2025-12-31</xbrli:endDate></xbrli:period></xbrli:context>
<xbrli:context id="c-2"><xbrli:entity><xbrli:identifier>0000000001</xbrli:identifier>
<xbrli:segment><xbrldi:explicitMember dimension="srt:ProductOrServiceAxis">x:CloudMember
</xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period>
<xbrli:startDate>2025-01-01</xbrli:startDate><xbrli:endDate>2025-12-31</xbrli:endDate>
</xbrli:period></xbrli:context>
<xbrli:context id="c-3"><xbrli:entity><xbrli:identifier>0000000001</xbrli:identifier>
</xbrli:entity><xbrli:period><xbrli:instant>2025-12-31</xbrli:instant></xbrli:period>
</xbrli:context>
</ix:resources></ix:header></div>
<table>
<tr><td><span>Total revenues</span></td><td>$</td><td><ix:nonFraction name="us-gaap:Revenues"
 contextRef="c-1" unitRef="usd" decimals="-6" scale="6" format="ixt:num-dot-decimal">9,552
</ix:nonFraction></td></tr>
<tr><td>Cloud revenues</td><td><ix:nonFraction name="us-gaap:Revenues" contextRef="c-2"
 unitRef="usd" decimals="-6" scale="6">5,000</ix:nonFraction></td></tr>
<tr><td>Product development</td><td><ix:nonFraction name="us-gaap:ResearchAndDevelopmentExpense"
 contextRef="c-1" unitRef="usd" decimals="-6" scale="6">2,679</ix:nonFraction></td></tr>
<tr><td>Other income (expense), net</td><td>(<ix:nonFraction
 name="us-gaap:OtherNonoperatingIncomeExpense" contextRef="c-1" unitRef="usd"
 decimals="-6" scale="6" sign="-">12</ix:nonFraction>)</td></tr>
<tr><td>Restructuring</td><td><ix:nonFraction name="us-gaap:RestructuringCharges"
 contextRef="c-1" unitRef="usd" decimals="-6" scale="6"
 format="ixt:fixed-zero">—</ix:nonFraction></td></tr>
</table></body></html>"""


def fact(tag: str, value: float, end: str = "2025-12-31") -> dict[str, Any]:
    return {
        "tag": tag,
        "value": value,
        "start": "2025-01-01",
        "end": end,
        "accn": "0000000001-26-000001",
    }


def test_contexts_skip_segments_and_keep_instants():
    found = contexts(DOC)
    assert found["c-1"] == ("2025-01-01", "2025-12-31")
    assert "c-2" not in found  # a product-line slice, not the whole company
    assert found["c-3"] == (None, "2025-12-31")


def test_tagged_numbers_apply_scale_sign_and_dashes():
    values = {item["tag"]: item["value"] for item in tagged_numbers(DOC)}
    assert values["Revenues"] == 9_552_000_000  # the segment value (5,000) is skipped
    assert values["ResearchAndDevelopmentExpense"] == 2_679_000_000
    assert values["OtherNonoperatingIncomeExpense"] == -12_000_000
    assert values["RestructuringCharges"] == 0


def test_row_label_is_the_text_of_the_row():
    item = next(i for i in tagged_numbers(DOC) if i["tag"] == "ResearchAndDevelopmentExpense")
    assert row_label(DOC, item["pos"]) == "Product development"


def test_check_fact_statuses():
    found = tagged_numbers(DOC)
    ok = check_fact(fact("Revenues", 9_552_000_000), found, DOC)
    assert ok["status"] == "match"
    assert (ok["shown"], ok["scale"], ok["label"]) == ("9,552", "millions", "Total revenues")
    wrong = check_fact(fact("Revenues", 9_600_000_000), found, DOC)
    assert wrong["status"] == "different" and wrong["found_value"] == 9_552_000_000
    other_year = check_fact(fact("Revenues", 9_552_000_000, end="2024-12-31"), found, DOC)
    assert other_year["status"] == "not_found"


class DocSec:
    """Serves one filing; any other accession number is unknown."""

    def submissions(self, cik: int) -> dict[str, Any]:
        recent = {"accessionNumber": ["0000000001-26-000001"], "primaryDocument": ["aaa-2025.htm"]}
        return {"filings": {"recent": recent, "files": []}}

    def document(self, cik: int, accn: str, doc: str) -> str:
        return DOC


def test_crosscheck_reports_every_row_with_a_link():
    sources = {
        "revenue": fact("Revenues", 9_552_000_000),
        "rd": fact("ResearchAndDevelopmentExpense", 2_679_000_000),
        "sm": {**fact("SellingAndMarketingExpense", 1.0), "accn": "0000000001-26-000099"},
    }
    result = {
        "target": "AAA",
        "peers": [],
        "companies": {"AAA": {"cik": 1, "periods": [{"end": "2025-12-31", "sources": sources}]}},
        "meta": {"run_id": "0123456789ab"},
    }
    report = crosscheck(DocSec(), result)
    assert report["counts"] == {"match": 2, "no_document": 1}
    first = report["rows"][0]
    assert first["document"].endswith("/000000000126000001/aaa-2025.htm")
    assert first["viewer"].startswith("https://www.sec.gov/ix?doc=/Archives/")
