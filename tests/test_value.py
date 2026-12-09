"""Value Assurance on the made-up Example Co. tracker."""

from datetime import date
from pathlib import Path

import pytest

from dayone.value import assess, read_actuals, read_tracker, weekly_update

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "value"
TODAY = date(2026, 12, 7)


def report():
    return assess(
        read_tracker(EXAMPLE / "initiatives.csv"),
        read_actuals(EXAMPLE / "actuals.csv"),
        TODAY,
        made_up=True,
    )


def test_every_planted_problem_is_flagged():
    flags = {r["id"]: r["flags"] for r in report()["initiatives"]}
    assert flags["G2"] == ["late", "stalled"]
    assert flags["P2"] == ["under-delivering"]  # $2.0M run rate against $3.0M
    assert flags["S3"] == ["booked early"]  # savings recorded at L2
    assert "stalled" in flags["F1"]
    assert flags["P1"] == [] and flags["I1"] == []


def test_forecast_weights_targets_by_stage():
    totals = report()["totals"]
    assert totals["target_usd"] == pytest.approx(33_700_000)
    # L5 at 100%, L4 at 90%, L3 at 75%, L2 at 50%, L1 at 25%, L0 at 10%
    expected = 12.3e6 + 0.9 * 6.2e6 + 0.75 * 4.0e6 + 0.5 * 4.2e6 + 0.25 * 6.0e6 + 0.1 * 1.0e6
    assert totals["forecast_usd"] == pytest.approx(expected)


def test_run_rate_uses_the_months_there_are():
    rows = {r["id"]: r for r in report()["initiatives"]}
    assert rows["S3"]["run_rate_usd"] == pytest.approx((40_000 + 45_000) / 2 * 12)
    assert rows["P2"]["run_rate_usd"] == pytest.approx((165_000 + 170_000 + 175_000) / 3 * 12)


def test_weekly_update_says_the_data_is_made_up(app):
    made = app.value_assurance(
        str(EXAMPLE / "initiatives.csv"),
        str(EXAMPLE / "actuals.csv"),
        "Example Co.",
        made_up=True,
        as_of="2026-12-07",
    )
    assert "Made-up data: Example Co. is a fictional company." in made["page"]
    assert made["checked"]["passed"] is True, made["checked"]["problems"]
    assert weekly_update(report(), "Example Co.").count("[r:value.") >= 10


def test_bad_trackers_are_refused(tmp_path):
    bad = tmp_path / "t.csv"
    bad.write_text("id,initiative\nX,Thing\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_tracker(bad)
