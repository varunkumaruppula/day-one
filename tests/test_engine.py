import statistics
from datetime import date

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dayone.engine import Period, align_periods, build_company, peer_stats
from tests.conftest import entry, facts_doc

YEAR = ("2024-01-01", "2024-12-31", "2025-02-01")


def company(method, **lines):
    tags = {
        "revenue": "Revenues",
        "cost_of_revenue": "CostOfRevenue",
        "sm": "SellingAndMarketingExpense",
        "ga": "GeneralAndAdministrativeExpense",
        "rd": "ResearchAndDevelopmentExpense",
        "sga": "SellingGeneralAndAdministrativeExpense",
        "operating_income": "OperatingIncomeLoss",
    }
    doc = facts_doc({tags[k]: [entry(v, *YEAR)] for k, v in lines.items()})
    return build_company(doc, "TEST", 1, "Test Co", method, years=1)


def test_lines_that_add_up_reconcile(method):
    c = company(method, revenue=100, cost_of_revenue=20, sm=30, ga=10, rd=15, operating_income=25)
    p = c.periods[0]
    assert p.recon["status"] == "reconciles"
    assert p.ratios["sm_pct"] == pytest.approx(0.30)
    assert p.values["sga"] == 40 and "sga" in p.derived


def test_unmapped_lines_become_other_items(method):
    c = company(method, revenue=100, cost_of_revenue=20, sm=30, ga=10, rd=15, operating_income=20)
    p = c.periods[0]
    assert p.recon["status"] == "other_items"
    assert p.ratios["other_opex_pct"] == pytest.approx(0.05)


def test_double_counting_is_caught(method):
    c = company(
        method, revenue=100, cost_of_revenue=20, sm=30, ga=10, rd=15, sga=40, operating_income=40
    )
    assert c.periods[0].recon["status"] == "over_mapped"


def test_missing_cost_of_revenue_is_flagged_not_guessed(method):
    c = company(method, revenue=100, sm=30, ga=10, rd=15, operating_income=25)
    assert c.periods[0].recon["status"] == "not_checked"
    assert "gross_margin_pct" not in c.periods[0].ratios


def _period(end: str, value: float) -> Period:
    return Period(
        date.fromisoformat(end),
        date.fromisoformat(end),
        {},
        {},
        [],
        {"sm_pct": value},
        {"status": "reconciles"},
    )


def test_peer_stats_match_the_statistics_module():
    peers = {f"P{i}": _period("2024-12-31", v) for i, v in enumerate([0.2, 0.25, 0.3, 0.4, 0.5])}
    out = peer_stats(_period("2024-12-31", 0.45), peers, "sm_pct")
    values = [0.2, 0.25, 0.3, 0.4, 0.5]
    assert out["median"] == statistics.median(values)
    assert out["p25"] == statistics.quantiles(values, n=4, method="inclusive")[0]
    assert out["gap_pts"] == pytest.approx(15.0)
    assert out["rank"] == 2 and out["of"] == 6


@settings(max_examples=60)
@given(st.lists(st.floats(0.01, 0.9), min_size=3, max_size=10), st.floats(0.01, 0.9))
def test_peer_stats_ignore_peer_order(values, target):
    peers = {f"P{i}": _period("2024-12-31", v) for i, v in enumerate(values)}
    reversed_peers = dict(reversed(list(peers.items())))
    a = peer_stats(_period("2024-12-31", target), peers, "sm_pct")
    b = peer_stats(_period("2024-12-31", target), reversed_peers, "sm_pct")
    assert a["median"] == pytest.approx(b["median"]) and a["rank"] == b["rank"]


@settings(max_examples=40)
@given(scale=st.floats(1, 1e6))
def test_ratios_ignore_units(scale, method):
    a = company(method, revenue=100, cost_of_revenue=20, sm=30, ga=10, rd=15, operating_income=25)
    b = company(
        method,
        revenue=100 * scale,
        cost_of_revenue=20 * scale,
        sm=30 * scale,
        ga=10 * scale,
        rd=15 * scale,
        operating_income=25 * scale,
    )
    for key, value in a.periods[0].ratios.items():
        assert b.periods[0].ratios[key] == pytest.approx(value, rel=1e-9, abs=1e-12)


def test_alignment_picks_the_closest_fiscal_year(method):
    target = company(method, revenue=100, sm=30)  # year ends 2024-12-31
    peer = build_company(
        facts_doc(
            {
                "Revenues": [
                    entry(50, "2023-09-01", "2024-08-31", "2024-10-01"),
                    entry(55, "2024-09-01", "2025-08-31", "2025-10-01"),
                ]
            }
        ),
        "PEER",
        2,
        "Peer",
        method,
        years=2,
    )
    aligned = align_periods(target, peer, tolerance_days=200)
    assert aligned[0].end == date(2024, 8, 31)  # 122 days away, not 243


def test_real_salesforce_ratio_from_sec_data(app):
    result = app.run_benchmark("CRM", app.method.peer_sets["software"])
    crm = result["companies"]["CRM"]["periods"][0]
    assert crm["end"] == "2026-01-31"
    assert crm["values"]["revenue"] == 41_525_000_000
    assert crm["ratios"]["sm_pct"] == pytest.approx(14_345_000_000 / 41_525_000_000)


def test_leave_one_out_on_the_real_run(crm_result):
    from dayone.engine import leave_one_out

    lines = leave_one_out(crm_result)["lines"]
    sm = lines["sm"]
    # peers' S&M: 25.8, 27.3, 27.4, 27.9 (median), 32.9, 33.0, 44.1 percent of revenue
    assert sm["low_gap_pts"] == pytest.approx(4.13, abs=0.01)
    assert sm["high_gap_pts"] == pytest.approx(6.90, abs=0.01)
    assert sm["same_side_every_time"] and not sm["fragile"]
    # dropping a peer below the median lifts the median most (DDOG is the median itself)
    assert sm["biggest_move_when_dropping"] == ["ADBE", "INTU", "WDAY"]
    assert lines["cost_of_revenue"]["fragile"]  # five peers, so four after dropping one
    for line in lines.values():
        assert line["low_gap_pts"] <= line["gap_pts"] <= line["high_gap_pts"]
