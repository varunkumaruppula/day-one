"""Client data intake checker on the made-up Example Co. extract."""

from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "intake"


def test_planted_problems_block_the_intake(app):
    report = app.check_intake(
        str(EXAMPLE / "trial_balance.csv"), str(EXAMPLE / "reported_pl.csv"), made_up=True
    )
    assert report["ready"] is False
    keys = {m["account_name"]: m["key"] for m in report["mapping"]}
    assert keys["Sales salaries and commissions"] == "sm"  # a cost, not revenue
    assert keys["Interest expense"] == "non_operating"
    assert keys["Strategic initiatives pool"] == "unmapped"
    assert {line for line, tie in report["ties"].items() if not tie["ties"]} == {
        "ga",
        "operating_income",
    }
    checks = {p["check"] for p in report["problems"]}
    assert checks == {"tie", "unmapped", "duplicate", "credit"}
    ga = next(p for p in report["problems"] if p["check"] == "tie" and p["line"] == "ga")
    assert "8400 Insurance" in ga["suspects"]


def test_a_clean_extract_is_ready(app, tmp_path):
    tb = tmp_path / "tb.csv"
    tb.write_text(
        "account_id,account_name,amount_usd\n1,Subscription revenue,100\n2,Hosting,20\n"
        "3,Advertising,30\n4,Engineering salaries,10\n5,Office rent,5\n",
        encoding="utf-8",
    )
    pl = tmp_path / "pl.csv"
    pl.write_text(
        "line,amount_usd\nrevenue,100\ncost_of_revenue,20\nsm,30\nrd,10\nga,5\n"
        "operating_income,35\n",
        encoding="utf-8",
    )
    report = app.check_intake(str(tb), str(pl))
    assert report["ready"] is True and report["problems"] == []


def test_missing_columns_are_refused(app, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("name,value\nx,1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        app.check_intake(str(bad), str(bad))
