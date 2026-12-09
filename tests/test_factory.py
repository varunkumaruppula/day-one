"""Method-to-agent factory: plain-words method in, scanner, skill and test out."""

import shutil
from pathlib import Path

import pytest

from dayone.factory import check_method, new_scanner
from dayone.scanners import generic, topics_from
from tests.test_proof import FLAT, company

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "method").mkdir()
    shutil.copy(ROOT / "method" / "scanners.md", tmp_path / "method" / "scanners.md")
    (tmp_path / "skills").mkdir()
    (tmp_path / "tests").mkdir()
    return tmp_path


def test_a_new_scanner_gets_a_method_a_skill_and_a_test(repo):
    paths = new_scanner(repo, "water", "Water use", [("water_risk", "water scarcity, drought")])
    assert [p.name for p in paths] == ["scanners.md", "SKILL.md", "test_scanner_water.py"]
    topics = topics_from((repo / "method" / "scanners.md").read_text(encoding="utf-8"))
    assert set(topics["water"]) == {"water_risk"}
    assert "name: water" in (repo / "skills" / "water" / "SKILL.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        new_scanner(repo, "water", "Again", [("x_y", "word")])  # exists already
    with pytest.raises(ValueError):
        new_scanner(repo, "tariffs", "Built in", [("x_y", "word")])


def test_the_new_scanner_runs_without_new_code(repo):
    new_scanner(repo, "water", "Water use", [("water_risk", "water scarcity, drought")])
    topics = topics_from((repo / "method" / "scanners.md").read_text(encoding="utf-8"))["water"]
    text = "A long drought in 2025 raised our costs at two plants that depend on river water."
    reports = {
        "AAA": {
            "accn": "a",
            "filed": "2026-02-01",
            "form": "10-K",
            "url": "u",
            "text": text,
            "words": 16,
        }
    }
    result = generic({"AAA": company("AAA", FLAT)}, reports, topics, "water")
    assert result["companies"][0]["topics"]["water_risk"]["covered"] is True


def test_check_method_finds_what_tools_cant_use(tmp_path):
    assert check_method(ROOT / "method")["ok"] is True
    (tmp_path / "bad.md").write_text(
        "| Parameter | Value |\n|---|---|\n| min_peers | three |\n", encoding="utf-8"
    )
    assert check_method(tmp_path)["problems"] == ["bad.md: parameter min_peers is not a number"]
