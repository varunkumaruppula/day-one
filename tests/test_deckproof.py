"""Deck Proof on the made-up sample deck (planted errors) and on decks written from the real
Salesforce run."""

from pathlib import Path

import pytest

from dayone.deckproof import NUM, Slide, check_deck, check_growth, load_sources, parse_number
from tests.conftest import CRM_RUN

ROOT = Path(__file__).resolve().parent.parent
DECKS = ROOT / "examples" / "deckproof"


def parsed(text: str):
    match = NUM.search(text)
    assert match
    return parse_number(match)


def test_numbers_are_read_the_way_people_write_them():
    assert parsed("$1,150M") == (1.15e9, "usd", 0.5e6)
    assert parsed("$1.2 billion") == pytest.approx((1.2e9, "usd", 0.05e9))
    assert parsed("18.0%") == (18.0, "pct", 0.05)
    assert parsed("6.6 points") == pytest.approx((6.6, "pts", 0.05))
    assert parsed("(5.0)")[0] == -5.0
    assert parsed("2025") is None  # a year, not an amount
    assert parsed("40-50")[0] == 40  # a range, not minus fifty


def test_growth_claims_are_recomputed():
    slide = Slide(
        1, texts=["Sales rose 10% from $200M to $220M, and costs fell 5% from $100M to $90M."]
    )
    problems = check_growth(slide)
    assert len(problems) == 1  # 200 -> 220 is +10%; 100 -> 90 is -10%, not -5%
    assert "-10.0%" in problems[0]["detail"]


def test_sample_deck_finds_every_planted_error():
    report = check_deck(
        DECKS / "sample_deck.pptx", sources=load_sources(DECKS / "sample_sources.csv")
    )
    found = {(p["slide"], p["check"], p["severity"]) for p in report["problems"]}
    assert found == {
        (2, "growth", "error"),  # 12% written, 15% actual
        (3, "total", "error"),  # 2025 total is 700, lines add up to 690
        (4, "consistency", "error"),  # revenue and margin differ from slide 2
        (4, "source", "warning"),  # no source line
        (4, "source", "error"),  # against the source table
        (5, "total", "error"),  # pie adds up to 95%
    }
    assert not any(p["slide"] == 6 for p in report["problems"])  # the CAGR is right
    assert report["passed"] is False


def test_real_run_deck_passes_and_a_planted_error_is_caught(app, stored_run):
    app.root = stored_run
    clean = app.check_deck(str(DECKS / "crm_from_run.pptx"), run_id=CRM_RUN)
    assert clean["passed"] is True and clean["warnings"] == 0
    planted = app.check_deck(str(DECKS / "crm_one_planted_error.pptx"), run_id=CRM_RUN)
    assert [(p["slide"], p["text"]) for p in planted["problems"]] == [(2, "7.6 points")]


def test_refuses_what_is_not_a_deck(app, tmp_path):
    with pytest.raises(ValueError):
        app.check_deck(str(tmp_path / "missing.pptx"))
    other = tmp_path / "notes.txt"
    other.write_text("not a deck", encoding="utf-8")
    with pytest.raises(ValueError):
        check_deck(other)
