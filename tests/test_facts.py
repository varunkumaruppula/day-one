from datetime import date

from dayone.facts import annual_facts, bucket_series
from tests.conftest import entry, facts_doc


def test_quarterly_numbers_are_ignored():
    doc = facts_doc(
        {
            "Revenues": [
                entry(100, "2024-01-01", "2024-12-31", "2025-02-01"),
                entry(30, "2024-10-01", "2024-12-31", "2025-02-01"),  # a quarter inside the 10-K
            ]
        }
    )
    facts = annual_facts(doc, "Revenues")
    assert list(facts) == [date(2024, 12, 31)]
    assert facts[date(2024, 12, 31)].value == 100


def test_periods_are_keyed_by_end_date_not_the_fy_field():
    # One 10-K reports three years; all three carry the filing's fy (2024).
    doc = facts_doc(
        {
            "Revenues": [
                entry(100, "2024-01-01", "2024-12-31", "2025-02-01", fy=2024),
                entry(90, "2023-01-01", "2023-12-31", "2025-02-01", fy=2024),
                entry(80, "2022-01-01", "2022-12-31", "2025-02-01", fy=2024),
            ]
        }
    )
    facts = annual_facts(doc, "Revenues")
    assert sorted(f.value for f in facts.values()) == [80, 90, 100]


def test_the_latest_filing_wins_for_restated_numbers():
    doc = facts_doc(
        {
            "Revenues": [
                entry(90, "2023-01-01", "2023-12-31", "2024-02-01", accn="A-23"),
                entry(95, "2023-01-01", "2023-12-31", "2025-02-01", accn="A-24"),  # restated
            ]
        }
    )
    assert annual_facts(doc, "Revenues")[date(2023, 12, 31)].value == 95


def test_as_of_ignores_later_filings():
    doc = facts_doc(
        {
            "Revenues": [
                entry(90, "2023-01-01", "2023-12-31", "2024-02-01", accn="A-23"),
                entry(95, "2023-01-01", "2023-12-31", "2025-02-01", accn="A-24"),
                entry(100, "2024-01-01", "2024-12-31", "2025-02-01", accn="A-24"),
            ]
        }
    )
    facts = annual_facts(doc, "Revenues", as_of=date(2024, 6, 30))
    assert list(facts) == [date(2023, 12, 31)]
    assert facts[date(2023, 12, 31)].value == 90


def test_53_week_years_count_as_annual():
    doc = facts_doc({"Revenues": [entry(100, "2024-02-04", "2025-02-01", "2025-03-01")]})
    assert len(annual_facts(doc, "Revenues")) == 1  # 363 days


def test_tag_preference_applies_period_by_period():
    # The company switched tags after 2022: each period takes the first tag with a value.
    doc = facts_doc(
        {
            "RevenueFromContractWithCustomerExcludingAssessedTax": [
                entry(100, "2024-01-01", "2024-12-31", "2025-02-01")
            ],
            "Revenues": [entry(80, "2022-01-01", "2022-12-31", "2023-02-01")],
        }
    )
    series = bucket_series(doc, ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax"])
    assert series[date(2024, 12, 31)].tag == "RevenueFromContractWithCustomerExcludingAssessedTax"
    assert series[date(2022, 12, 31)].tag == "Revenues"
