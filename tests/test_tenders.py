"""Public-sector scout on the made-up sample response."""

from pathlib import Path

import pytest

SAMPLE = (
    Path(__file__).resolve().parent.parent / "examples" / "tenders" / "sample_opportunities.json"
)


def test_fits_and_skips(app):
    found = app.public_sector_scout(str(SAMPLE), as_of="2026-12-08")
    assert found["made_up"] is True
    assert [f["notice_id"] for f in found["fits"]] == ["madeup-0001", "madeup-0005"]
    reasons = {s["notice_id"]: s["reason"] for s in found["skipped"]}
    assert reasons["madeup-0002"] == "4 days to respond"
    assert reasons["madeup-0003"].startswith("set aside")
    assert "outside the offer" in reasons["madeup-0004"]
    top = found["fits"][0]
    assert "Proposals must not exceed 20 pages." in top["checklist"]


def test_live_needs_a_key(app, monkeypatch):
    monkeypatch.delenv("SAM_API_KEY", raising=False)
    with pytest.raises(ValueError, match="SAM_API_KEY"):
        app.public_sector_scout(live=True)


def test_other_files_are_refused(app, tmp_path):
    other = tmp_path / "x.json"
    other.write_text('{"hello": 1}', encoding="utf-8")
    with pytest.raises(ValueError):
        app.public_sector_scout(str(other))
