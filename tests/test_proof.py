"""Promise vs. Proof on made-up companies: did announced cuts show up and last?"""

from datetime import date
from pathlib import Path

from dayone.engine import CompanyData, Period
from dayone.proof import (
    DEFAULT_RULES,
    charge_programs,
    promise_vs_proof,
    repeat_companies,
    rules_from,
    series,
    verdict,
)

ROOT = Path(__file__).resolve().parent.parent


def company(ticker: str, core: dict[int, float], restructuring: dict[int, float] | None = None):
    """A made-up company with revenue 1,000 a year and the given core cost share."""
    periods = []
    for year, share in core.items():
        values = {
            "revenue": 1000.0,
            "sm": share * 1000 * 0.5,
            "rd": share * 1000 * 0.3,
            "ga": share * 1000 * 0.2,
            "operating_income": (0.9 - share) * 1000,
        }
        if restructuring and year in restructuring:
            values["restructuring"] = restructuring[year]
        periods.append(
            Period(
                end=date(year, 12, 31),
                start=date(year, 1, 1),
                values=values,
                sources={},
                derived=[],
                ratios={},
                recon={},
            )
        )
    return CompanyData(ticker=ticker, cik=1, name=f"{ticker} Example Inc.", periods=periods[::-1])


FLAT = {2021: 0.40, 2022: 0.40, 2023: 0.40, 2024: 0.40, 2025: 0.40}


def action(ticker: str, filed: str, accn: str) -> dict:
    return {
        "ticker": ticker,
        "filed": filed,
        "accn": accn,
        "headline": {"workforce": "approximately 10%"},
        "quotes": ["The Company approved a plan to reduce its workforce by approximately 10%."],
        "url": f"https://www.sec.gov/Archives/{accn}",
    }


def test_series_is_oldest_first_with_core_cost():
    rows = series(company("AAA", {2023: 0.5, 2022: 0.6}))
    assert [r["end"].year for r in rows] == [2022, 2023]
    assert round(rows[0]["core_pct"], 6) == 0.6


def test_verdict_words():
    edge = DEFAULT_RULES
    assert verdict({}, edge) == "too early"
    assert verdict({"next": {"end": 1, "vs_peers_pts": -2.0}}, edge) == "early gain"
    assert verdict({"next": {"end": 1, "vs_peers_pts": 0.5}}, edge) == "no clear edge yet"
    both = {"next": {"end": 1, "vs_peers_pts": -2.0}, "latest": {"end": 2, "vs_peers_pts": -3.0}}
    assert verdict(both, edge) == "kept costs down"
    faded = {"next": {"end": 1, "vs_peers_pts": -2.0}, "latest": {"end": 2, "vs_peers_pts": 0.0}}
    assert verdict(faded, edge) == "faded"
    late = {"next": {"end": 1, "vs_peers_pts": 0.0}, "latest": {"end": 2, "vs_peers_pts": -1.5}}
    assert verdict(late, edge) == "late gain"
    none = {"next": {"end": 1, "vs_peers_pts": 0.0}, "latest": {"end": 2, "vs_peers_pts": 0.2}}
    assert verdict(none, edge) == "no clear edge"


def test_kept_costs_down_and_faded_against_flat_peers():
    companies = {
        "AAA": company("AAA", {2021: 0.52, 2022: 0.50, 2023: 0.45, 2024: 0.44, 2025: 0.44}),
        "DDD": company("DDD", {2021: 0.50, 2022: 0.50, 2023: 0.47, 2024: 0.49, 2025: 0.505}),
        "BBB": company("BBB", FLAT),
        "CCC": company("CCC", FLAT),
    }
    actions = [action("AAA", "2023-02-01", "a-1"), action("DDD", "2023-02-01", "d-1")]
    report = promise_vs_proof(companies, actions, {}, dict(DEFAULT_RULES))
    by_ticker = {p["ticker"]: p for p in report["programs"]}
    aaa, ddd = by_ticker["AAA"], by_ticker["DDD"]
    assert aaa["base_end"] == "2022-12-31"
    assert round(aaa["next"]["vs_peers_pts"], 6) == -5.0  # 50% -> 45%, peers flat
    assert round(aaa["latest"]["vs_peers_pts"], 6) == -6.0
    assert aaa["verdict"] == "kept costs down"
    assert ddd["verdict"] == "faded"  # -3 points at first, +0.5 by the latest year
    assert report["summary"]["judged"] == 2
    assert report["untrusted_text"] is True


def test_announced_after_the_last_year_is_too_early():
    companies = {"AAA": company("AAA", FLAT), "BBB": company("BBB", FLAT)}
    report = promise_vs_proof(
        companies, [action("AAA", "2026-03-01", "a-9")], {}, dict(DEFAULT_RULES)
    )
    assert report["programs"][0]["verdict"] == "too early"


def test_large_charges_without_an_8k_count_as_a_program():
    rows = series(company("AAA", FLAT, restructuring={2024: 12.0}))  # 1.2% of revenue
    found = charge_programs("AAA", rows, [], dict(DEFAULT_RULES))
    assert [p["filed"] for p in found] == ["2024-12-31"]
    assert round(found[0]["charges_pct"], 6) == 0.012
    # the same charges near an announced 8-K belong to that program
    assert charge_programs("AAA", rows, [date(2024, 3, 1)], dict(DEFAULT_RULES)) == []


def test_repeat_companies_within_two_years():
    programs = [
        {"ticker": "AAA", "filed": "2023-01-10"},
        {"ticker": "AAA", "filed": "2024-06-01"},
        {"ticker": "BBB", "filed": "2020-01-01"},
        {"ticker": "BBB", "filed": "2024-01-01"},
    ]
    assert repeat_companies(programs, 24) == ["AAA"]


def test_rules_come_from_the_method_file():
    text = (ROOT / "method" / "proof.md").read_text(encoding="utf-8")
    assert rules_from(text) == DEFAULT_RULES
    assert rules_from(None) == DEFAULT_RULES
