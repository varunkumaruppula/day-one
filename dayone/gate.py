"""Quality gate: check every tool against known answers before consultants use it.

The gold set (gate/gold.json) holds answers a person checked: how 8-K sentences should be
classified, which errors a sample deck has, that the Salesforce memo passes and a planted
wrong number fails, that the hand check matched 224 of 224 facts, and what the intake and
Value Assurance examples must flag. The gate runs offline on files in the repo, so it can
run in CI before every release.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .deckproof import check_deck, load_sources
from .intake import check_intake, read_rows
from .radar import classify_leadership
from .value import assess, read_actuals, read_tracker
from .verify import check_draft


def _case(name: str, kind: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "kind": kind, "passed": passed, "detail": detail}


def run_gate(root: Path, method_texts: dict[str, str]) -> dict[str, Any]:
    gold = json.loads((root / "gate" / "gold.json").read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []

    # 1) leadership classifier: precision and recall on top-role changes
    hits = misses = false_alarms = 0
    for i, item in enumerate(gold["classify"], start=1):
        found = classify_leadership(item["sentence"])
        got = found[0] if found else None
        ok = got == item["expected"]
        hits += int(ok and got is not None)
        misses += int(item["expected"] is not None and got != item["expected"])
        false_alarms += int(item["expected"] is None and got is not None)
        cases.append(
            _case(f"classify {i}", "classify", ok, f"expected {item['expected']}, got {got}")
        )
    precision = hits / (hits + false_alarms) if hits + false_alarms else 1.0
    recall = hits / (hits + misses) if hits + misses else 1.0

    # 2) Deck Proof finds every planted error and nothing else
    deck = gold["deck"]
    report = check_deck(root / deck["file"], sources=load_sources(root / deck["sources"]))
    found_set = {(p["slide"], p["check"], p["severity"]) for p in report["problems"]}
    expected = {tuple(x) for x in deck["expected"]}
    cases.append(
        _case(
            "deck planted errors",
            "deck",
            found_set == expected,
            f"missed {sorted(expected - found_set)}, extra {sorted(found_set - expected)}",
        )
    )

    # 3) the checker passes a correct memo and fails a planted wrong number
    memo = gold["memo"]
    run = json.loads((root / memo["run"]).read_text(encoding="utf-8"))
    corpus = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted((root / memo["evidence"]).rglob("*.txt"))
    )
    text = (root / memo["file"]).read_text(encoding="utf-8")
    clean = check_draft(run, text, corpus)
    planted = check_draft(run, text.replace(memo["plant"]["from"], memo["plant"]["to"], 1), corpus)
    cases.append(
        _case("memo passes", "verify", clean["passed"], f"{len(clean['problems'])} problems")
    )
    cases.append(
        _case(
            "planted number fails",
            "verify",
            not planted["passed"],
            f"{len(planted['problems'])} problems found",
        )
    )

    # 4) the hand check: every fact matched the filing's own table
    cross = json.loads((root / gold["crosscheck"]["file"]).read_text(encoding="utf-8"))
    rate = cross["counts"].get("match", 0) / cross["checked"] if cross["checked"] else 0.0
    cases.append(
        _case(
            "hand check",
            "crosscheck",
            rate >= gold["crosscheck"]["min_match"],
            f"{cross['counts'].get('match', 0)} of {cross['checked']} matched",
        )
    )

    # 5) the intake checker flags the planted problems
    intake = gold["intake"]
    tb = read_rows(root / intake["trial_balance"], ("account_id", "account_name", "amount_usd"))
    pl = {
        r["line"]: float(r["amount_usd"])
        for r in read_rows(root / intake["reported"], ("line", "amount_usd"))
    }
    checked = check_intake(tb, pl, method_texts.get("intake"), made_up=True)
    checks = sorted({p["check"] for p in checked["problems"]})
    untied = sorted(k for k, t in checked["ties"].items() if not t["ties"])
    cases.append(
        _case(
            "intake problems",
            "intake",
            checks == intake["expected_checks"] and untied == intake["expected_untied"],
            f"checks {checks}, untied {untied}",
        )
    )

    # 6) Value Assurance flags the planted slippage
    value = gold["value"]
    assessed = assess(
        read_tracker(root / value["tracker"]),
        read_actuals(root / value["actuals"]),
        date.fromisoformat(value["as_of"]),
        method_texts.get("value"),
        True,
    )
    flags = {r["id"]: r["flags"] for r in assessed["initiatives"]}
    wrong = {k: flags.get(k) for k, v in value["expected_flags"].items() if flags.get(k) != v}
    cases.append(
        _case("value flags", "value", not wrong, f"wrong: {wrong}" if wrong else "all match")
    )

    # 7) the saved radar study shows the known events
    radar = json.loads((root / gold["radar"]["file"]).read_text(encoding="utf-8"))
    by_ticker = {c["ticker"]: {s["signal"] for s in c["signals"]} for c in radar["companies"]}
    for item in gold["radar"]["expected"]:
        signals = by_ticker.get(item["ticker"], set())
        ok = item["has"] in signals if "has" in item else item["lacks"] not in signals
        what = f"has {item['has']}" if "has" in item else f"lacks {item['lacks']}"
        cases.append(
            _case(f"radar {item['ticker']} {what}", "radar", ok, ", ".join(sorted(signals)))
        )

    passed = sum(1 for c in cases if c["passed"])
    return {
        "passed": passed == len(cases),
        "score": passed,
        "of": len(cases),
        "classifier": {"precision": precision, "recall": recall, "cases": len(gold["classify"])},
        "cases": cases,
        "note": "Known answers from gate/gold.json. Add a case whenever a tool changes or a bug "
        "is fixed, so the same mistake can't come back.",
    }
