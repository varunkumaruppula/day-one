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


def test_every_shown_number_has_its_source():
    """Each company's share, its peers' shares and its profit trace to a filing line."""
    _, data = page_data()
    src = data["src"]
    for group in ("software", "retail"):
        for c in data["cost"][group]:
            if "lines" not in c:
                continue
            margin = {"k": "margin", "v": c["margin"]["v"], "peers": c["margin"]["peers"]}
            for line in [*c["lines"], margin]:
                if line["v"] is None:
                    continue
                key = "operating_income" if line["k"] == "margin" else line["k"]
                for t in [c["t"], *line["peers"]]:
                    period = src[t]["p"][c["ends"][t]]
                    tag, usd, filing = period[key]
                    shown = line["v"] if t == c["t"] else line["peers"][t]
                    share = round(usd / period["revenue"][1] * 100, 1)
                    assert abs(share - shown) < 0.051, (c["t"], t, key)
                    if tag:
                        accn, form, _ = src[t]["f"][filing]
                        assert re.fullmatch(r"\d{10}-\d{2}-\d{6}", accn)
                        assert form.startswith("10-K")


def test_confidence_next_steps_and_news_come_from_real_inputs():
    _, data = page_data()
    software = {c["t"]: c for c in data["cost"]["software"]}
    sm = next(line for line in software["CRM"]["lines"] if line["k"] == "sm")
    assert sm["c"][0] == "high" and "left out" in sm["c"][1]
    intuit = {line["c"][0] for line in software["INTU"]["lines"] if line["v"] is not None}
    assert intuit == {"low"}
    assert data["next"]["sm"]["h"] and data["next"]["sm"]["ask"] and data["next"]["closing"]
    assert all(row[1] > data["cutoff"] for row in data["news"])
    assert all(row[4].startswith("https://www.sec.gov/") for row in data["news"])
    assert "SYSTEM NOTE" in data["trick"]["planted"] and len(data["trick"]["real"]) == 2


def test_team_features_are_on_the_page_and_demos_say_so():
    page, _ = page_data()
    for part in (
        "teamtools",
        "srcDlg",
        "drawer",
        "recheckBtn",
        "team",
        "room",
        "safety",
        "pilot",
        "pmap",
    ):
        assert f'id="{part}"' in page, part
    assert page.count('class="dtag">Demo</span>') >= 3
    assert "Example Co. (a made-up company)" in page
    assert "no live AI on this public page" in page
    assert "There are no results yet" in page
    assert "In simple words" in page and "How the 25 tools fit into an adviser's work" in page
