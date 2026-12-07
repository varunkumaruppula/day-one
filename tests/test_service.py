"""End to end, offline: the same snapshot of SEC data must give the same run."""

import pytest

from dayone.service import OutOfScope


def test_offline_run_reproduces_the_published_example(app, crm_result):
    result = app.run_benchmark("CRM", app.method.peer_sets["software"])
    assert result["meta"]["run_id"] == crm_result["meta"]["run_id"]
    for metric, st in crm_result["stats"]["p0"].items():
        assert result["stats"]["p0"][metric]["median"] == pytest.approx(st["median"])
    assert result["sizing"]["total_stretch_usd"] == pytest.approx(
        crm_result["sizing"]["total_stretch_usd"]
    )


def test_flags_explain_missing_data(app):
    result = app.run_benchmark("CRM", app.method.peer_sets["software"])
    flagged = {(f["type"], f["ticker"]) for f in result["flags"]}
    assert ("not_reconciled", "WDAY") in flagged and ("not_reconciled", "INTU") in flagged


def test_reports_are_written(app):
    result = app.run_benchmark("CRM", app.method.peer_sets["software"])
    assert result["reports"]["html"].endswith("report.html")
    assert result["reports"]["xlsx"].endswith("benchmark.xlsx")


def test_bad_inputs_are_refused(app):
    with pytest.raises(ValueError):
        app.run_benchmark("CRM", ["ADBE"])  # fewer than 2 peers
    with pytest.raises(ValueError):
        app.run_benchmark("CRM", ["ADBE", "NOW"], years=9)
    with pytest.raises(ValueError):
        app.run_benchmark("CRM", ["ADBE", "NOW"], shares={"sm": 1.5})


def test_financial_companies_are_out_of_scope(app, monkeypatch):
    original = app.sec.submissions

    def bank_like(cik):
        data = original(cik)
        return {**data, "sic": "6021", "sicDescription": "National Commercial Banks"}

    monkeypatch.setattr(app.sec, "submissions", bank_like)
    with pytest.raises(OutOfScope, match="interest, claims or property income"):
        app.run_benchmark("CRM", ["ADBE", "NOW"])


def test_peers_are_proposed_from_the_curated_set(app):
    proposal = app.propose_peers("CRM")
    assert proposal["peer_set"] == "software"
    assert "CRM" not in proposal["peers"] and "ADBE" in proposal["peers"]
