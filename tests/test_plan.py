"""Issue tree to work plan, and interview checks, on made-up examples."""

from pathlib import Path

from dayone.plan import check_synthesis, check_tree, interview_guide, parse_tree

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_the_example_tree_shows_every_planted_problem(app):
    text = (EXAMPLES / "plan" / "issue_tree.md").read_text(encoding="utf-8")
    result = app.check_issue_tree(text)
    checks = sorted((p["severity"], p["check"]) for p in result["problems"])
    assert checks == [
        ("blocker", "no data"),
        ("warning", "duplicate"),
        ("warning", "single split"),
        ("warning", "single split"),
    ]
    weeks = {row["question"]: row["week"] for row in result["plan"]}
    assert weeks["Can research and development cost come down?"] == 1  # public data only
    assert weeks["Can hosting cost per customer fall?"] == 2  # waits for cloud bills
    assert result["ready"] is False


def test_a_good_tree_is_ready():
    tree = parse_tree(
        "# How can we cut cost by 2 points in 12 months?\n"
        "- Sales cost\n  - Coverage | analysis: reps per account | data: CRM extract\n"
        "  - Channels | analysis: spend by channel | data: spend file\n"
        "- Back office\n  - Finance | analysis: FTE per $1B | data: HR extract\n"
        "  - Real estate | analysis: occupancy | data: lease schedule\n"
    )
    result = check_tree(tree)
    assert result["ready"] is True and result["problems"] == [] and result["leaves"] == 4


def test_guide_and_synthesis():
    guide = interview_guide(["Small accounts can move to inside sales"])
    assert "## H1: Small accounts can move to inside sales" in guide
    assert "confidential" in guide
    notes = {"n1": "We moved accounts under $50,000 a year to inside sales and self-serve."}
    good = (
        '# H1: Small accounts\n\nSupports: "We moved accounts under $50,000 a year to '
        'inside sales and self-serve."'
    )
    assert check_synthesis(notes, good, ["Small accounts"])["passed"] is True
    bad = '# H1: Small accounts\n\nThey said "we moved every account to self-serve overnight".'
    checks = {p["check"] for p in check_synthesis(notes, bad, ["Small accounts"])["problems"]}
    assert checks == {"quote", "verdict"}


def test_the_example_synthesis_checks_against_its_notes(app):
    folder = EXAMPLES / "interviews"
    hypotheses = [x for x in (folder / "hypotheses.txt").read_text().splitlines() if x]
    result = app.check_synthesis(
        [str(p) for p in sorted(folder.glob("notes_*.md"))],
        (folder / "synthesis.md").read_text(encoding="utf-8"),
        hypotheses,
    )
    assert result["passed"] is True, result["problems"]
