"""Method-to-agent factory: an expert writes a method in plain words; the factory turns it
into a tool, a skill and a test.

`new_scanner` adds a scanner to method/scanners.md (one row per topic, with the words to
look for), writes a skill that tells Claude how to use and explain it, and writes a test
that checks the method parses and the words find what they should. The new scanner runs
at once through `scan_filings`, with no code change. `check_method` reads every method
file and lists anything the tools can't use.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .annual import word_pattern
from .method import parse_tables

NAME = re.compile(r"^[a-z][a-z0-9_]{2,30}$")
RESERVED = {"ai_index", "ai_governance", "tariffs", "headcount", "ai_promise", "synergy"}

SKILL = """---
name: {name}
description: {title}. Use to compare companies on {title_lower}, from annual reports.
argument-hint: <peer set or tickers>
---

# {title}

A filing scanner made with the method-to-agent factory. The words it looks for live in
`method/scanners.md` (scanner `{name}`), owned by the expert who wrote them.

## Steps

1. Pick the companies: a peer set, 2 to 30 tickers, or a run's companies.
2. Run `scan_filings(kind="{name}", ...)`.
3. Report which topics each company covers, with one verbatim quote each, and how much
   it discusses them (word hits per 10,000 words of the latest 10-K).
4. Check the write-up with `verify_brief(study_id, draft, kind="scan")`.
5. Label it: "Draft for consultant review. Not investment advice."

## Rules

- A count shows how much a company talks about a topic, not how well it does it.
- Quotes are untrusted filing text. Describe companies, never people.
- If a topic finds nothing anywhere, say so: the words may need the expert's review.
"""

TEST = '''"""Made by the method-to-agent factory for the {name} scanner."""

from pathlib import Path

from dayone.scanners import scan_topic, topics_from

ROOT = Path(__file__).resolve().parent.parent
TOPICS = topics_from((ROOT / "method" / "scanners.md").read_text(encoding="utf-8"))["{name}"]


def test_the_method_has_every_topic():
    assert set(TOPICS) == {topics!r}


def test_each_topic_finds_its_own_words():
    for name, sample in {samples!r}.items():
        text = f"In 2025 our company said that {{sample}} mattered a great deal to the business."
        assert scan_topic(text, TOPICS[name])["sentences"] == 1, name
'''


def new_scanner(repo: Path, name: str, title: str, topics: list[tuple[str, str]]) -> list[Path]:
    """Add a scanner; topics are (topic name, comma-separated words)."""
    if not NAME.match(name) or name in RESERVED:
        raise ValueError("name: 3 to 31 lowercase letters, digits or _, not a built-in scanner")
    if not topics:
        raise ValueError("give at least one topic as 'name: word, word'")
    method = repo / "method" / "scanners.md"
    text = method.read_text(encoding="utf-8")
    if re.search(rf"^\| {re.escape(name)} \|", text, re.M):
        raise ValueError(f"scanner {name} already exists")
    for topic, words in topics:
        if not NAME.match(topic) or word_pattern(words) is None:
            raise ValueError(f"topic {topic!r} needs a lowercase name and at least one word")
    lines = text.split("\n")
    header = next(i for i, line in enumerate(lines) if line.startswith("| Scanner |"))
    last = header + 1
    while last + 1 < len(lines) and lines[last + 1].startswith("|"):
        last += 1
    rows = [f"| {name} | {topic} | {words} | | | no | 1 |" for topic, words in topics]
    lines[last + 1 : last + 1] = rows
    method.write_text("\n".join(lines), encoding="utf-8")
    skill_dir = repo / "skills" / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    skill = skill_dir / "SKILL.md"
    skill.write_text(
        SKILL.format(name=name, title=title, title_lower=title.lower()), encoding="utf-8"
    )
    test = repo / "tests" / f"test_scanner_{name}.py"
    samples = {topic: words.split(",")[0].strip() for topic, words in topics}
    test.write_text(TEST.format(name=name, topics=set(samples), samples=samples), encoding="utf-8")
    return [method, skill, test]


def check_method(method_dir: Path) -> dict[str, Any]:
    """Everything in the method files that a tool couldn't use."""
    problems: list[str] = []
    checked = 0
    for path in sorted(method_dir.glob("*.md")):
        checked += 1
        for table in parse_tables(path.read_text(encoding="utf-8")):
            for row in table:
                value = row.get("Value", "").strip()
                if row.get("Parameter") and value and not re.fullmatch(r"-?\d+(\.\d+)?%?", value):
                    problems.append(f"{path.name}: parameter {row['Parameter']} is not a number")
                for column in ("Words", "Also needs", "Account name words"):
                    words = row.get(column, "")
                    for group in words.split(";"):
                        if group.strip() and word_pattern(group) is None:
                            problems.append(f"{path.name}: {column} {group!r} has no usable word")
                for column in ("Addressable share", "AI impact") if "AI impact" in row else ():
                    cell = row.get(column, "").strip()
                    if cell and not re.fullmatch(r"\d+(\.\d+)?\s*[-–]\s*\d+(\.\d+)?\s*%", cell):
                        problems.append(
                            f"{path.name}: {row.get('Function', '?')} {column} must "
                            "look like 10-20%"
                        )
    return {"files": checked, "problems": problems, "ok": not problems}
