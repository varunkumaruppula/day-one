"""Benchmark analyst on made-up XBRL frames."""

from typing import Any

import pytest

from dayone.frames import benchmark_question, chart_svg

FRAMES = {
    "Revenues": [
        {"cik": 1, "val": 1000.0, "accn": "r-1", "end": "2025-12-31", "entityName": "Alpha Inc."},
        {"cik": 2, "val": 2000.0, "accn": "r-2", "end": "2026-01-31", "entityName": "Beta Inc."},
        {"cik": 3, "val": 500.0, "accn": "r-3", "end": "2025-12-31", "entityName": "Gamma Inc."},
    ],
    "ResearchAndDevelopmentExpense": [
        {"cik": 1, "val": 100.0, "accn": "d-1", "end": "2025-12-31", "entityName": "Alpha Inc."},
        {"cik": 2, "val": 500.0, "accn": "d-2", "end": "2026-01-31", "entityName": "Beta Inc."},
    ],
}


class FramesSec:
    def __init__(self) -> None:
        self.urls: list[str] = []

    def tickers(self) -> dict[str, Any]:
        return {
            "AAA": {"cik": 1, "title": "Alpha"},
            "BBB": {"cik": 2, "title": "Beta"},
            "CCC": {"cik": 3, "title": "Gamma"},
        }

    def get_json(self, url: str, max_age_days: float | None = None) -> Any:
        self.urls.append(url)
        tag = url.split("/us-gaap/")[1].split("/")[0]
        if tag not in FRAMES:
            raise FileNotFoundError(url)  # no frame for this tag
        return {"data": FRAMES[tag]}


def test_a_share_of_revenue_across_named_companies(method):
    sec = FramesSec()
    report = benchmark_question(sec, method, "rd", 2025, tickers=["AAA", "BBB", "CCC"])
    assert [(r["ticker"], r["rd_pct"]) for r in report["companies"]] == [
        ("BBB", 0.25),
        ("AAA", 0.1),
    ]
    assert report["missing"] == ["CCC"]  # tags R&D another way, or not at all
    assert report["stats"]["median_pct"] == pytest.approx(0.175)
    assert "000000000" in report["companies"][0]["url"] or "/2/" in report["companies"][0]["url"]
    assert all("CY2025" in url for url in sec.urls)


def test_every_filer_above_a_revenue_floor_in_dollars(method):
    report = benchmark_question(
        FramesSec(), method, "revenue", 2025, min_revenue=900, per_revenue=False
    )
    assert [r["ticker"] for r in report["companies"]] == ["BBB", "AAA"]
    assert report["measure"] == "revenue_usd"


def test_bad_questions_are_refused(method):
    with pytest.raises(ValueError):
        benchmark_question(FramesSec(), method, "happiness", 2025)
    with pytest.raises(ValueError):
        benchmark_question(FramesSec(), method, "rd", 1990)


def test_chart_marks_the_median_and_the_highlight(method):
    report = benchmark_question(FramesSec(), method, "rd", 2025, tickers=["AAA", "BBB"])
    svg = chart_svg(report, highlight=["AAA"])
    assert svg.startswith("<svg") and "median 17.5%" in svg and "#1f6feb" in svg


def test_service_saves_the_answer_and_its_chart(app, monkeypatch):
    sec = FramesSec()
    monkeypatch.setattr(app.sec, "get_json", sec.get_json, raising=False)
    monkeypatch.setattr(app.sec, "tickers", sec.tickers, raising=False)
    report = app.benchmark_question("rd", 2025, tickers=["AAA", "BBB"])
    assert report["chart_svg_path"].endswith("chart.svg")
    draft = (
        "Draft for consultant review. Not investment advice.\n"
        "The median is 17.5% [r:frames.stats.median_pct] of revenue."
    )
    assert app.verify_brief(report["study_id"], draft, kind="frames")["passed"] is True
