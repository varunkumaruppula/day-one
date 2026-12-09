from dayone.verify import check_draft


def test_the_example_memo_passes(crm_result, crm_memo, crm_corpus):
    report = check_draft(crm_result, crm_memo, crm_corpus)
    assert report["passed"], report["problems"]
    assert report["checked"]["numbers"] >= 20 and report["checked"]["quotes"] == 3


def test_a_wrong_tagged_number_is_caught(crm_result, crm_corpus):
    draft = "Sales and marketing is 36.5% [r:stats.p0.sm_pct.target] of revenue."
    problems = check_draft(crm_result, draft, crm_corpus)["problems"]
    assert problems and problems[0]["type"] == "tag_mismatch"


def test_an_unknown_key_is_caught(crm_result):
    problems = check_draft(crm_result, "It is 34.5% [r:stats.p0.nope.target].")["problems"]
    assert problems[0]["type"] == "unknown_key"


def test_an_unsupported_untagged_number_is_caught(crm_result):
    problems = check_draft(crm_result, "Savings could reach $9.99B a year.")["problems"]
    assert problems[0]["type"] == "unsupported_number"


def test_rounding_is_allowed_but_only_as_written(crm_result):
    # target is 34.545%: "34.5%" is a correct rounding, "34.6%" is not
    ok = check_draft(crm_result, "S&M is 34.5% [r:stats.p0.sm_pct.target].")
    bad = check_draft(crm_result, "S&M is 34.6% [r:stats.p0.sm_pct.target].")
    assert ok["passed"] and not bad["passed"]


def test_an_altered_quote_is_caught(crm_result, crm_corpus):
    draft = (
        '"We expect that sales and marketing expenses will decrease sharply as a '
        'percentage of revenues over time."'
    )
    problems = check_draft(crm_result, draft, crm_corpus)["problems"]
    assert problems[0]["type"] == "quote_not_found"


def test_numbers_inside_a_verbatim_quote_are_not_double_checked(crm_result, crm_corpus):
    draft = (
        '"In fiscal 2026, approximately $586 million of costs were incurred related to '
        'our restructuring initiatives"'
    )
    assert check_draft(crm_result, draft, crm_corpus)["passed"]


def test_ranking_claims_are_checked(crm_result):
    right = "Salesforce has the second-highest sales and marketing ratio."
    wrong = "Salesforce has the highest sales and marketing ratio."
    assert check_draft(crm_result, right)["passed"]
    problems = check_draft(crm_result, wrong)["problems"]
    assert problems[0]["type"] == "ranking"


def test_urls_are_ignored(crm_result):
    draft = "See https://www.sec.gov/Archives/edgar/data/1108524/000110852426000060/x.htm#55%"
    assert check_draft(crm_result, draft)["passed"]


def test_saved_robustness_numbers_are_accepted_only_when_saved(crm_result):
    from dayone.engine import leave_one_out

    draft = "Dropping any one peer leaves the S&M gap between 4.1 pts and 6.9 pts."
    assert not check_draft(crm_result, draft)["passed"]
    extra = {"robustness": leave_one_out(crm_result)}
    assert check_draft(crm_result, draft, "", extra)["passed"]
    tagged = "The low end is 4.1 pts [r:robustness.lines.sm.low_gap_pts]."
    assert check_draft(crm_result, tagged, "", extra)["passed"]
