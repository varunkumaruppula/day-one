"""Restructuring atlas: adding up Promise vs. Proof results fairly."""

import pytest

from dayone.atlas import atlas, summarize


def program(verdict: str, filed: str = "2023-02-01", nxt: float | None = None) -> dict:
    p = {"ticker": "AAA", "filed": filed, "verdict": verdict}
    if nxt is not None:
        p["next"] = {"end": "2023-12-31", "vs_peers_pts": nxt}
    return p


def test_rates_compare_programs_with_the_same_evidence():
    row = summarize(
        [
            program("kept costs down", nxt=-2.0),
            program("late gain", nxt=0.5),
            program("faded", nxt=-1.5),
            program("no clear edge", nxt=0.2),
            program("early gain", nxt=-1.2),
            program("no clear edge yet", nxt=0.4),
            program("too early"),
        ]
    )
    assert (row["programs"], row["two_years"], row["one_year"]) == (7, 4, 2)
    assert row["kept_costs_down_pct"] == pytest.approx(0.25)
    assert row["held_pct"] == pytest.approx(0.5)  # kept down or late gain, of four
    assert row["early_gain_pct"] == pytest.approx(0.5)
    assert row["median_next_vs_peers_pts"] == pytest.approx(-0.5)


def test_atlas_adds_up_by_sector_and_year():
    reports = {
        "alpha": {
            "programs": [program("kept costs down", "2022-03-01")],
            "summary": {"repeat_companies": []},
        },
        "beta": {
            "programs": [program("faded", "2023-05-01"), program("too early", "2026-01-01")],
            "summary": {"repeat_companies": ["AAA"]},
        },
    }
    result = atlas(reports)
    assert result["overall"]["two_years"] == 2
    assert set(result["by_year"]) == {"2022", "2023", "2026"}
    assert result["sectors"]["beta"]["programs"] == 2
    assert result["repeat_companies"]["beta"] == ["AAA"]
    assert {p["sector"] for p in result["programs"]} == {"alpha", "beta"}
