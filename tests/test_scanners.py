"""Filing scanners on made-up annual reports. Companies and people here are invented."""

from datetime import date
from typing import Any

import pytest

from dayone.annual import matching_sentences, section, word_pattern
from dayone.scanners import (
    Topic,
    ai_governance,
    deal_years,
    employees_in,
    ranks,
    tariffs,
    topics_from,
)
from tests.conftest import facts_doc
from tests.test_proof import FLAT, company

FILLER = [
    f"Filler sentence number {i} about the business and its many loyal customers."
    for i in range(40)
]
# one paragraph per line, as html_to_text writes a filing
TEN_K = "\n".join(
    [
        "EXAMPLE CLOUD, INC.",
        "TABLE OF CONTENTS",
        "Item 1. Business",
        "4",
        "Item 1A. Risk Factors",
        "12",
        "Item 1. Business",
        "Example Cloud sells software. We use artificial intelligence to improve the "
        "productivity of our support teams and lower costs.",
        "Our AI agents answer routine customer questions for thousands of customers every day.",
        *FILLER,
        "Human Capital",
        "As of December 31, 2025, we had approximately 900 employees in our sales and marketing "
        "organization, including sales development.",
        "As of December 31, 2025, we had approximately 2,400 full- and part-time employees "
        "across 12 countries.",
        "For example, a large retailer that uses our platform has 50,000 employees in many stores.",
        "Item 1A. Risk Factors",
        "Our use of artificial intelligence may expose us to regulatory scrutiny, including under "
        "the EU AI Act and other AI laws.",
        "Our board of directors oversees risks from artificial intelligence through its audit "
        "committee each quarter.",
        "Tariffs on components we import from China and Vietnam could raise our costs by $12 "
        "million next year.",
        "See Item 1A. Risk Factors in this report for more information about the risks we face.",
        *FILLER,
        "Item 1B. Unresolved Staff Comments",
        "None.",
    ]
)


def test_short_capital_words_match_only_in_capitals():
    pattern = word_pattern("AI, efficien")
    assert pattern.search("our AI tools") and pattern.search("efficiencies grew")
    assert not pattern.search("he said so") and not pattern.search("Ai is a name")


def test_section_skips_the_table_of_contents_and_cross_references():
    risks = section(TEN_K, "1A")
    assert risks.startswith("Item 1A. Risk Factors\nOur use of artificial intelligence")
    assert "Unresolved" not in risks
    business = section(TEN_K + "\n" * 2 + "x" * 2000, "1")
    assert "Human Capital" in business


def test_sentences_need_every_word_group_and_a_number_when_asked():
    board = matching_sentences(
        TEN_K,
        word_pattern("board of directors, committee"),
        (word_pattern("artificial intelligence, AI"), word_pattern("oversee, oversight")),
    )
    assert board == [
        "Our board of directors oversees risks from artificial intelligence through its audit "
        "committee each quarter."
    ]
    priced = matching_sentences(TEN_K, word_pattern("tariff"), needs_number=True)
    assert len(priced) == 1 and "$12 million" in priced[0]


def test_employees_are_the_dated_total_not_a_team_or_a_customer():
    count, sentence = employees_in(TEN_K)
    assert count == 2400
    assert sentence.startswith("As of December 31, 2025, we had approximately 2,400")


def report(text: str, filed: str = "2026-02-15", words: int | None = None) -> dict[str, Any]:
    return {
        "accn": f"a-{filed}",
        "filed": filed,
        "form": "10-K",
        "url": "https://example",
        "text": text,
        "words": words or len(text.split()),
    }


TOPICS = topics_from(
    "| Scanner | Topic | Words | Also needs | Section | Number needed | Weight |\n"
    "|---|---|---|---|---|---|---|\n"
    "| g | risk_factor | artificial intelligence, AI | | 1A | no | 1 |\n"
    "| g | board_oversight | board of directors, committee | artificial intelligence, AI; oversee, "
    "oversees, oversight | | no | 1 |\n"
    "| t | talk | tariff | | | no | 1 |\n"
    "| t | quantified | tariff | | | yes | 2 |\n"
    "| t | sourcing | China, Mexico, Vietnam | tariff, import | | no | 1 |\n"
)


def test_governance_covered_missing_and_unknown():
    companies = {"AAA": company("AAA", FLAT), "BBB": company("BBB", FLAT)}
    no_risk_section = "We sell software. Our board of directors meets often to review strategy."
    result = ai_governance(
        companies, {"AAA": report(TEN_K), "BBB": report(no_risk_section)}, TOPICS["g"]
    )
    rows = {r["ticker"]: r for r in result["companies"]}
    assert rows["AAA"]["covered_count"] == 2 and rows["AAA"]["missing"] == []
    assert rows["BBB"]["unknown"] == ["risk_factor"]  # no Item 1A found: unknown, not missing
    assert rows["BBB"]["missing"] == ["board_oversight"]


def test_tariffs_rank_and_only_read_a_newer_quarterly():
    companies = {"AAA": company("AAA", FLAT), "BBB": company("BBB", FLAT)}
    quiet = report("We sell software to many customers in many countries across the world today.")
    older_q = report(
        "Tariff tariff tariff on imports from Mexico cost us $5 million this year.",
        filed="2025-11-01",
    )
    result = tariffs(companies, {"AAA": report(TEN_K), "BBB": quiet}, {"BBB": older_q}, TOPICS["t"])
    first, second = result["companies"]
    assert first["ticker"] == "AAA" and first["countries"] == ["China", "Vietnam"]
    assert len(second["reports"]) == 1  # the 10-Q is older than the 10-K, so it's skipped


def test_ranks_share_places_on_ties():
    assert ranks({"a": 1.0, "b": 2.0, "c": 2.0}) == {"a": 0.0, "b": 0.75, "c": 0.75}


def test_deal_years_come_from_cash_paid_for_acquisitions():
    target = company("AAA", {2023: 0.4, 2024: 0.4})  # revenue 1,000 a year
    spend = facts_doc(
        {
            "PaymentsToAcquireBusinessesNetOfCashAcquired": [
                {
                    "val": 120.0,
                    "start": "2024-01-01",
                    "end": "2024-12-31",
                    "filed": "2025-02-01",
                    "form": "10-K",
                    "accn": "a-1",
                    "fy": 2024,
                },
                {
                    "val": 10.0,
                    "start": "2023-01-01",
                    "end": "2023-12-31",
                    "filed": "2024-02-01",
                    "form": "10-K",
                    "accn": "a-0",
                    "fy": 2023,
                },
            ]
        }
    )
    years = deal_years(target, spend, 0.05)
    assert [y["end"] for y in years] == ["2024-12-31"]
    assert years[0]["acquisitions_share_pct"] == pytest.approx(0.12)


class ScanSec:
    """Made-up annual reports for the fixture companies."""

    def submissions(self, cik: int) -> dict[str, Any]:
        recent = {
            "form": ["10-K"],
            "accessionNumber": [f"k-{cik}"],
            "primaryDocument": ["k.htm"],
            "filingDate": [f"{date.today().year}-02-15"],
            "items": [""],
        }
        return {"filings": {"recent": recent, "files": []}}

    def document(self, cik: int, accn: str, doc: str) -> str:
        return (
            "<html><body>"
            + "".join(f"<p>{line}</p>" for line in TEN_K.split("\n"))
            + "</body></html>"
        )


def test_scan_is_saved_and_its_quotes_check(app, monkeypatch):
    fake = ScanSec()
    monkeypatch.setattr(app.sec, "submissions", fake.submissions, raising=False)
    monkeypatch.setattr(app.sec, "document", fake.document, raising=False)
    result = app.scan_filings("ai_governance", tickers=["CRM", "ADBE"])
    assert {r["ticker"] for r in result["companies"]} == {"CRM", "ADBE"}
    draft = (
        "Draft for consultant review. Not investment advice.\n"
        'One 10-K says: "Our board of directors oversees risks from artificial intelligence '
        'through its audit committee each quarter."'
    )
    checked = app.verify_brief(result["study_id"], draft, kind="scan")
    assert checked["passed"] is True, checked["problems"]
    with pytest.raises(ValueError):
        app.scan_filings("horoscopes", tickers=["CRM", "ADBE"])


def test_topic_is_a_plain_record():
    topic = Topic("x", None, (), "", False, 1.0)
    assert topic.weight == 1.0


def test_ai_promises_are_measured_and_quoted(app, monkeypatch):
    fake = ScanSec()
    monkeypatch.setattr(app.sec, "submissions", fake.submissions, raising=False)
    monkeypatch.setattr(app.sec, "document", fake.document, raising=False)
    report = app.promise_vs_proof(tickers=["CRM", "ADBE", "NOW"], years=3, kind="ai")
    assert report["kind"] == "ai"
    assert {p["ticker"] for p in report["programs"]} == {"CRM", "ADBE", "NOW"}
    first = report["programs"][0]
    assert first["source"] == "AI statement in a 10-K"
    assert "productivity of our support teams" in first["quotes"][0]
    with pytest.raises(ValueError):
        app.promise_vs_proof(tickers=["CRM", "ADBE"], kind="vibes")
