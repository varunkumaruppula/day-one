"""First-meeting brief on the real Salesforce run, with made-up filings for the events."""

from dayone.meeting import compose, nested, questions_from, render
from tests.conftest import CRM_RUN
from tests.test_radar import RadarSec


def test_brief_is_built_checked_and_labeled(app, stored_run, monkeypatch):
    app.root = stored_run
    fake = RadarSec()
    monkeypatch.setattr(app.sec, "submissions", fake.submissions, raising=False)
    monkeypatch.setattr(app.sec, "document", fake.document, raising=False)
    brief = app.meeting_brief("CRM", run_id=CRM_RUN)
    page = brief["page"]
    assert page.startswith("Draft for consultant review. Not investment advice.")
    assert brief["checked"]["passed"] is True, brief["checked"]["problems"]
    assert brief["checked"]["checked"]["numbers"] >= 5
    assert "## Questions to open with" in page and "1. " in page
    assert "Sales and marketing" in page  # Salesforce's biggest gap in the run


def test_questions_follow_what_the_data_shows():
    table = questions_from(
        "| Topic | Question |\n|---|---|\n| ceo_change | New CEO? |\n| sm | Why S&M? |\n"
        "| weak_track_record | What is different? |\n"
    )
    run = {
        "target": "AAA",
        "peers": ["BBB", "CCC"],
        "meta": {"run_id": "0123456789ab"},
        "stats": {"p0": {}},
        "companies": {
            "AAA": {
                "name": "AAA Inc.",
                "periods": [{"end": "2025-12-31", "values": {"revenue": 100.0}}],
            }
        },
        "sizing": {
            "lines": {
                "sm": {
                    "bucket": "Sales and marketing",
                    "gap_pts": 3.0,
                    "target_pct": 0.3,
                    "median_pct": 0.27,
                    "sized": True,
                    "conservative_usd": 1.5,
                    "stretch_usd": 2.0,
                }
            }
        },
    }
    events = [{"signal": "ceo_change", "filed": "2026-05-05", "quote": "", "url": ""}]
    programs = [
        {
            "filed": "2023-01-01",
            "verdict": "no clear edge",
            "source": "8-K",
            "latest": {"vs_peers_pts": 1.5},
        }
    ]
    stake = {"cost": {"conservative_usd": 1.5e6, "stretch_usd": 2e6}}
    facts = compose(run, stake, events, programs, {}, table)
    assert [q["topic"] for q in facts["questions"]] == ["ceo_change", "weak_track_record", "sm"]
    page = render(facts, "2025-12-08", "2026-12-08")
    assert "no sized line" not in page and "Cost, a year" in page


def test_nested_quotes_use_single_marks():
    assert nested("the “Company” said") == "the ‘Company’ said"
