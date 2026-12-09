"""Value at stake on made-up companies, and on the real Salesforce run."""

from datetime import date

import pytest

from dayone.stake import _calendar_gap, average_balance, value_at_stake
from tests.conftest import CRM_RUN, facts_doc


def balance(val: float, end: str, form: str = "10-Q", filed: str = "2026-02-15") -> dict:
    return {"val": val, "end": end, "filed": filed, "form": form, "accn": f"a-{end}", "fy": 2025}


QUARTERS = ("2025-03-31", "2025-06-30", "2025-09-30")


def company(
    revenue: float,
    cogs: float,
    receivables: list[float],
    payables: float = 0.0,
    inventory: float = 0.0,
) -> tuple[dict, dict]:
    """A made-up company: its latest year in run format, and its balance sheet facts.
    receivables: three quarter ends, then the year end."""
    period = {
        "end": "2025-12-31",
        "values": {"revenue": revenue, "cost_of_revenue": cogs, "operating_income": revenue * 0.1},
    }
    ar = [balance(v, d) for v, d in zip(receivables[:3], QUARTERS, strict=True)]
    ar.append(balance(receivables[3], "2025-12-31", form="10-K"))
    entries = {"AccountsReceivableNetCurrent": ar}
    if payables:
        entries["AccountsPayableCurrent"] = [balance(payables, "2025-12-31", form="10-K")]
    if inventory:
        entries["InventoryNet"] = [balance(inventory, "2025-12-31", form="10-K")]
    return {"periods": [period], "cik": 1}, facts_doc(entries)


def run_of(companies: dict[str, tuple[dict, dict]]) -> tuple[dict, dict]:
    run = {"target": "TGT1", "companies": {t: c for t, (c, _) in companies.items()}, "sizing": {}}
    return run, {t: f for t, (_, f) in companies.items()}


def test_days_use_the_quarter_average_not_the_year_end_peak():
    # the target bills once a year: receivables peak at the year end
    run, facts = run_of(
        {
            "TGT1": company(365.0, 100.0, [40.0, 40.0, 40.0, 120.0]),  # average 60 -> 60 days
            "P1": company(365.0, 100.0, [30.0] * 4),
            "P2": company(365.0, 100.0, [40.0] * 4),
            "P3": company(365.0, 100.0, [50.0] * 4),
        }
    )
    report = value_at_stake(run, facts)
    dso = report["working_capital"]["levers"]["dso"]
    assert dso["basis"] == "average of four quarter ends"
    assert dso["target_days"] == pytest.approx(60.0)
    assert dso["target_year_end_days"] == pytest.approx(120.0)
    assert dso["median_days"] == pytest.approx(40.0)
    assert dso["cash_release_conservative_usd"] == pytest.approx(20 * 1.0 * 0.5)  # 20 days x $1
    assert dso["cash_release_stretch_usd"] == pytest.approx(20.0)


def test_payables_days_are_skipped_when_cost_of_revenue_is_small():
    run, facts = run_of(
        {
            "TGT1": company(1000.0, 200.0, [50.0] * 4, payables=30.0),
            "P1": company(1000.0, 200.0, [50.0] * 4, payables=60.0),
            "P2": company(1000.0, 200.0, [50.0] * 4, payables=60.0),
            "P3": company(1000.0, 200.0, [50.0] * 4, payables=60.0),
        }
    )
    dpo = value_at_stake(run, facts)["working_capital"]["levers"]["dpo"]
    assert "aren't meaningful" in dpo["note"] and "cash_release_conservative_usd" not in dpo


def test_paying_faster_than_peers_is_a_lever_for_a_retailer():
    run, facts = run_of(
        {
            "TGT1": company(1000.0, 700.0, [10.0] * 4, payables=70.0, inventory=140.0),
            "P1": company(1000.0, 700.0, [10.0] * 4, payables=105.0, inventory=70.0),
            "P2": company(1000.0, 700.0, [10.0] * 4, payables=105.0, inventory=70.0),
            "P3": company(1000.0, 700.0, [10.0] * 4, payables=105.0, inventory=70.0),
        }
    )
    levers = value_at_stake(run, facts)["working_capital"]["levers"]
    assert levers["dpo"]["gap_days"] == pytest.approx(365 * 35 / 700)  # pays 18 days sooner
    assert levers["dio"]["gap_days"] == pytest.approx(365 * 70 / 700)
    assert levers["dio"]["basis"] == "year end only"  # no quarterly inventory reported


def test_too_few_peers_are_not_sized():
    run, facts = run_of(
        {
            "TGT1": company(365.0, 100.0, [60.0] * 4),
            "P1": company(365.0, 100.0, [30.0] * 4),
            "P2": company(365.0, 100.0, [30.0] * 4),
        }
    )
    assert (
        "fewer than 3 peers"
        in value_at_stake(run, facts)["working_capital"]["levers"]["dso"]["note"]
    )


def test_calendar_gap_ignores_the_year():
    assert _calendar_gap(date(2025, 12, 31), date(2026, 1, 31)) == pytest.approx(31, abs=1)
    assert _calendar_gap(date(2026, 8, 30), date(2026, 1, 31)) > 45


def test_average_needs_four_quarter_ends():
    facts = facts_doc({"AccountsReceivableNetCurrent": [balance(10.0, "2025-12-31", "10-K")]})
    assert average_balance(facts, ["AccountsReceivableNetCurrent"], date(2025, 12, 31)) is None


def test_real_run_is_saved_and_citable(app, stored_run):
    app.root = stored_run
    report = app.value_at_stake(CRM_RUN)
    assert report["target"] == "CRM"
    assert report["cost"]["conservative_usd"] > 0
    cash = report["working_capital"]["cash_release_conservative_usd"]
    draft = (
        "Draft for consultant review. Not investment advice.\n"
        f"Collecting faster could release ${cash / 1e9:.2f} billion "
        "[r:stake.working_capital.cash_release_conservative_usd] once."
    )
    checked = app.verify_pack(CRM_RUN, draft)
    assert checked["passed"] is True, checked["problems"]
