"""Case simulator and quality gate."""

import pytest

from dayone.casesim import _number, check_answers
from tests.conftest import CRM_RUN


def test_case_hides_answers_and_grades_them(app, stored_run):
    app.root = stored_run
    case = app.new_case(CRM_RUN)
    assert all("answer" not in q for q in case["questions"])
    assert "sales and marketing" in case["facts"][0]
    right = app.check_case(case["case_id"], ["34.5%", "27.9%", "6.6", "$1.4 billion", "S&M"])
    assert right["score"] == 5
    wrong = app.check_case(case["case_id"], ["40%", "20%", "1", "$9 billion", "r&d"])
    assert wrong["score"] == 0 and wrong["graded"][0]["answer"] == "34.5%"


def test_numbers_are_read_as_people_write_them():
    assert _number("$1.4 billion") == pytest.approx(1.4e9)
    assert _number("1,378m") == pytest.approx(1.378e9)
    assert _number("6.6 points") == pytest.approx(6.6)


def test_partial_answers_are_graded_as_far_as_they_go():
    case = {
        "questions": [
            {"id": "q1", "kind": "pts", "answer": 6.6},
            {"id": "q2", "kind": "pts", "answer": 1.0},
        ]
    }
    assert check_answers(case, ["6.5"])["score"] == 1


def test_the_quality_gate_passes(app):
    result = app.quality_gate()
    failed = [c for c in result["cases"] if not c["passed"]]
    assert result["passed"] is True, failed
    assert result["classifier"]["precision"] == 1.0
