"""The one-click showcase page: its data block parses and its labels stay on."""

import json
import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "showcase" / "index.html"
START = '<script type="application/json" id="dayone-data">'
END = "</script><!-- /dayone-data -->"


def page_data() -> tuple[str, dict]:
    page = PAGE.read_text(encoding="utf-8")
    blob = page[page.index(START) + len(START) : page.index(END)]
    return page, json.loads(blob.replace("<\\/", "</"))


def test_data_block_has_every_section():
    _, data = page_data()
    for key in ("cost", "radar", "proof", "baseline", "backtest", "deck", "checker", "memo"):
        assert data[key], key
    software = {c["t"] for c in data["cost"]["software"]}
    assert {"CRM", "HUBS", "DDOG"} <= software


def test_numbers_match_the_saved_salesforce_run():
    _, data = page_data()
    crm = next(c for c in data["cost"]["software"] if c["t"] == "CRM")
    sm = next(line for line in crm["lines"] if line["k"] == "sm")
    assert (sm["v"], sm["med"], sm["gap"]) == (34.5, 27.9, 6.6)
    assert data["checker"]["facts"]["gap"] == 6.6


def test_labels_and_no_outside_scripts():
    page, _ = page_data()
    assert "Draft for consultant review" in page
    assert "Not investment advice" in page
    assert "Made-up company and numbers" in page
    assert "<script src" not in page


def test_every_one_of_the_25_tools_has_a_demo():
    page, data = page_data()
    meta = page.split("const META = [", 1)[1].split("];", 1)[0]
    slugs = re.findall(r"^  \['(\w+)', ['\"]", meta, re.M)
    assert len(slugs) == 25 and len(set(slugs)) == 25
    demo_block = page.split("const DEMO = {", 1)[1].split("\nconst toolDlg", 1)[0]
    demos = set(re.findall(r"^  (\w+)\(el\) \{", demo_block, re.M))
    assert demos == set(slugs)
    tools = data["tools"]
    needed = "brief stake tenders synergy value kickoff ask headcount intake issuetree interviews"
    needed += " aiindex governance tariffs atlas levers factory graph gate case"
    for key in needed.split():
        assert tools[key], key
    assert len(tools["gate"]) == 20 and all(row["ok"] for row in tools["gate"])


def test_sample_data_demos_say_so():
    page, data = page_data()
    for label in (
        "Made-up company (Example Co.)",
        "Made-up notices",
        "Made-up company and made-up ledger",
        "Made-up example, with problems",
        "Made-up interview notes",
        "Fill with made-up demo values",
    ):
        assert label in page, label
    assert data["tools"]["levers"]["label"].startswith("MADE-UP")
