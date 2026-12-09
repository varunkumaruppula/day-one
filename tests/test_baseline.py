"""Fair baseline on made-up companies (revenue 1,000 a year)."""

from datetime import date

import pytest

from dayone.baseline import DEFAULT_RULES, fair_baseline
from tests.test_proof import company

TARGET = company("TTT", {2022: 0.50, 2023: 0.45, 2024: 0.44})


def peers(shares: dict[int, float], n: int = 3) -> dict:
    return {f"P{i}": company(f"P{i}", shares) for i in range(n)}


def test_flat_peers_make_fair_equal_naive():
    report = fair_baseline(
        TARGET, peers({2022: 0.4, 2023: 0.4, 2024: 0.4}), date(2022, 12, 31), dict(DEFAULT_RULES)
    )
    assert report["base_end"] == "2022-12-31"
    first, second = report["years"]
    assert first["naive_saving_usd"] == pytest.approx(50.0)  # 5 points of 1,000
    assert first["fair_saving_usd"] == pytest.approx(50.0)
    assert report["totals"]["difference_usd"] == pytest.approx(0.0)


def test_falling_peer_costs_are_not_paid_as_savings():
    report = fair_baseline(
        TARGET, peers({2022: 0.40, 2023: 0.38, 2024: 0.36}), date(2022, 12, 31), dict(DEFAULT_RULES)
    )
    first, second = report["years"]
    assert first["peer_change_pts"] == pytest.approx(-2.0)
    assert first["adjusted_baseline_pct"] == pytest.approx(0.48)
    assert first["fair_saving_usd"] == pytest.approx(30.0)  # 48% - 45% of 1,000
    assert second["fair_saving_usd"] == pytest.approx(20.0)  # 46% - 44%
    assert report["totals"]["naive_saving_usd"] == pytest.approx(110.0)
    assert report["totals"]["difference_usd"] == pytest.approx(60.0)


def test_big_peer_moves_are_capped_and_flagged():
    report = fair_baseline(
        TARGET, peers({2022: 0.40, 2023: 0.30, 2024: 0.30}), date(2022, 12, 31), dict(DEFAULT_RULES)
    )
    first = report["years"][0]
    assert first["peer_change_pts"] == pytest.approx(-10.0)
    assert first["peer_change_used_pts"] == pytest.approx(-5.0)
    assert any("capped" in f for f in first["flags"])


def test_too_few_peers_and_deals_are_flagged():
    deals = [{"filed": "2023-06-01", "signal": "deal_completed"}]
    report = fair_baseline(
        TARGET,
        peers({2022: 0.4, 2023: 0.3, 2024: 0.3}, n=2),
        date(2022, 12, 31),
        dict(DEFAULT_RULES),
        deals,
    )
    first = report["years"][0]
    assert first["peer_change_used_pts"] == 0.0
    assert any("fewer than 3 peers" in f for f in first["flags"])
    assert any("a deal closed on 2023-06-01" in f for f in first["flags"])


def test_base_date_must_be_near_a_fiscal_year():
    with pytest.raises(ValueError):
        fair_baseline(TARGET, peers({2022: 0.4}), date(2010, 1, 1), dict(DEFAULT_RULES))
