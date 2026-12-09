"""AI savings map: no numbers without an expert's assumptions."""

from pathlib import Path

import pytest

from dayone.levers import assumptions_from, savings_map
from tests.conftest import CRM_RUN

ROOT = Path(__file__).resolve().parent.parent


def test_the_shipped_table_is_empty_so_nothing_is_computed(app, stored_run):
    app.root = stored_run
    report = app.ai_savings_map(CRM_RUN)
    assert report["functions"] == []
    assert {s["reason"] for s in report["skipped"]} == {"no ranges or source yet"}
    assert report["totals"]["saving_high_usd"] == 0


def test_made_up_demo_values_are_labeled_and_multiplied(app, stored_run):
    app.root = stored_run
    report = app.ai_savings_map(CRM_RUN, str(ROOT / "examples/levers/assumptions_made_up.md"))
    assert report["made_up_assumptions"] is True
    assert report["assumptions_label"].startswith("MADE-UP EXAMPLE VALUES")
    support = next(r for r in report["functions"] if r["function"] == "Customer support")
    assert support["saving_low_usd"] == pytest.approx(support["pool_usd"] * 0.15 * 0.20)
    assert support["saving_high_usd"] == pytest.approx(support["pool_usd"] * 0.25 * 0.40)


def test_rows_need_both_ranges_and_a_source():
    rows, label = assumptions_from(
        "Expert table\n\n| Function | Cost line | Addressable share | AI impact | Source |\n"
        "|---|---|---|---|---|\n| A | ga | 10-20% | 5-10% | interviews 2026 |\n"
        "| B | ga | 10-20% | | |\n| C | ga | 30-10% | 5-10% | x |\n"
    )
    assert label == "Expert table"
    assert [r["addressable"] is not None and r["impact"] is not None for r in rows] == [
        True,
        False,
        False,
    ]


def test_sga_only_companies_share_one_pool():
    run = {
        "target": "R",
        "meta": {"run_id": "0123456789ab"},
        "companies": {
            "R": {"periods": [{"end": "2025-12-31", "values": {"revenue": 1000.0, "sga": 200.0}}]}
        },
    }
    text = (
        "| Function | Cost line | Addressable share | AI impact | Source |\n|---|---|---|---|---|\n"
        "| Finance | ga | 10-20% | 10-20% | expert |\n"
        "| Sales ops | sm | 10-20% | 10-20% | expert |\n"
    )
    report = savings_map(run, text, made_up=False)
    assert {r["line"] for r in report["functions"]} == {"sga"}
    assert any("SG&A only" in n for n in report["notes"])
