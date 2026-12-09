"""Day-Zero kickoff pack on the real Salesforce run, with made-up filings for the text."""

import pytest

from dayone.kickoff import _usd, _year_end, lists_from
from tests.conftest import CRM_RUN
from tests.test_scanners import ScanSec


@pytest.mark.parametrize(
    ("case_type", "section"),
    [
        ("cost", "## Cost against peers"),
        ("growth", "## Growth against peers"),
        ("pricing", "## Margins and input costs"),
        ("mna", "## Deals and write-downs"),
    ],
)
def test_each_case_type_builds_a_checked_pack(app, stored_run, monkeypatch, case_type, section):
    app.root = stored_run
    fake = ScanSec()
    monkeypatch.setattr(app.sec, "submissions", fake.submissions, raising=False)
    monkeypatch.setattr(app.sec, "document", fake.document, raising=False)
    made = app.kickoff_pack("CRM", case_type, run_id=CRM_RUN)
    page = made["page"]
    assert page.startswith("Draft for consultant review. Not investment advice.")
    assert section in page and "## First-week questions" in page and "## Data request" in page
    assert made["checked"]["passed"] is True, made["checked"]["problems"]


def test_cost_pack_counts_employees_from_the_annual_report(app, stored_run, monkeypatch):
    app.root = stored_run
    fake = ScanSec()
    monkeypatch.setattr(app.sec, "submissions", fake.submissions, raising=False)
    monkeypatch.setattr(app.sec, "document", fake.document, raising=False)
    page = app.kickoff_pack("CRM", "cost", run_id=CRM_RUN)["page"]
    assert "approximately 2,400 full- and part-time employees" in page


def test_helpers_and_refusals(app):
    assert _usd(498_301) == "$498k" and _usd(2.14e9) == "$2.1bn"
    assert _year_end("0131") == "January 31" and _year_end("1399") == "?"
    questions, requests = lists_from(
        "| Case type | First-week question |\n|---|---|\n| cost | Why? |\n| growth | How? |\n",
        "cost",
    )
    assert questions == ["Why?"] and requests == []
    with pytest.raises(ValueError):
        app.kickoff_pack("CRM", "astrology", run_id=CRM_RUN)
