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


def test_checks_are_saved_shown_in_the_report_and_citable(app, stored_run):
    app.root = stored_run
    report = app.peer_robustness("962b6476e7e3")
    assert report["lines"]["sm"]["same_side_every_time"]
    page = (stored_run / "runs" / "962b6476e7e3" / "report.html").read_text(encoding="utf-8")
    assert "Leave one peer out" in page and "Draft for consultant review" in page
    draft = "Dropping any one peer leaves the S&M gap between 4.1 pts and 6.9 pts."
    assert app.verify_pack("962b6476e7e3", draft)["passed"]
