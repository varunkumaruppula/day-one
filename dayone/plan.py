"""Issue tree to work plan, and the expert interview checks.

Issue tree: a case team writes the client's question and splits it into branches and
leaves as Markdown bullets. Each leaf names its analysis and its data:

    # How can Example Co. cut core cost by 3 points in 18 months?
    - Can sales and marketing cost come down?
      - Is coverage too broad? | analysis: accounts per rep vs peers | data: CRM extract

The checker finds what a manager would: a split with only one branch, duplicates, leaves
with no analysis or data, a tree too deep, and sibling branches that may overlap. It then
lays out the work plan and the data request list.

Interviews: an interview guide from the team's hypotheses, and a check that a synthesis
quotes the notes word for word and gives every hypothesis a verdict with evidence.
"""

from __future__ import annotations

import re
from typing import Any

from .verify import QUOTE, _normalize

STOP = {
    "the",
    "a",
    "an",
    "of",
    "to",
    "in",
    "and",
    "or",
    "is",
    "are",
    "can",
    "do",
    "does",
    "how",
    "what",
    "which",
    "our",
    "its",
    "it",
    "be",
    "by",
    "for",
    "on",
    "with",
    "too",
}
VERDICTS = ("supports", "breaks", "mixed", "unclear")


def parse_tree(text: str) -> dict[str, Any]:
    question = ""
    nodes: list[dict[str, Any]] = []
    stack: list[tuple[int, dict[str, Any]]] = []
    for raw in text.splitlines():
        if raw.startswith("#") and not question:
            question = raw.lstrip("#").strip()
            continue
        match = re.match(r"^(\s*)[-*]\s+(.*)$", raw)
        if not match:
            continue
        indent = len(match.group(1).replace("\t", "    "))
        parts = [p.strip() for p in match.group(2).split("|")]
        item: dict[str, Any] = {"text": parts[0], "children": [], "analysis": "", "data": ""}
        for part in parts[1:]:
            key, _, value = part.partition(":")
            if key.strip().lower() in ("analysis", "data"):
                item[key.strip().lower()] = value.strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        (stack[-1][1]["children"] if stack else nodes).append(item)
        stack.append((indent, item))
    return {"question": question, "branches": nodes}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z&]+", text.lower()) if w not in STOP and len(w) > 2}


def check_tree(tree: dict[str, Any], max_depth: int = 4, max_leaves: int = 25) -> dict[str, Any]:
    problems: list[dict[str, str]] = []
    leaves: list[dict[str, Any]] = []
    seen: dict[str, int] = {}

    def walk(items: list[dict[str, Any]], path: list[str], depth: int) -> None:
        if len(items) == 1:
            problems.append(
                {
                    "severity": "warning",
                    "check": "single split",
                    "detail": f"'{path[-1] if path else tree['question']}' splits into "
                    "one branch only; a split needs two or more",
                }
            )
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                wa, wb = _words(items[a]["text"]), _words(items[b]["text"])
                if wa and wb and len(wa & wb) / len(wa | wb) >= 0.6:
                    problems.append(
                        {
                            "severity": "warning",
                            "check": "overlap",
                            "detail": f"'{items[a]['text']}' and '{items[b]['text']}' may overlap",
                        }
                    )
        for item in items:
            key = item["text"].lower()
            seen[key] = seen.get(key, 0) + 1
            if depth > max_depth:
                problems.append(
                    {
                        "severity": "warning",
                        "check": "depth",
                        "detail": f"'{item['text']}' is {depth} levels deep",
                    }
                )
            if item["children"]:
                walk(item["children"], [*path, item["text"]], depth + 1)
            else:
                leaves.append({**item, "branch": path[0] if path else item["text"]})
                for field in ("analysis", "data"):
                    if not item[field]:
                        problems.append(
                            {
                                "severity": "blocker",
                                "check": f"no {field}",
                                "detail": f"leaf '{item['text']}' has no {field}",
                            }
                        )

    if not tree["question"]:
        problems.append(
            {
                "severity": "blocker",
                "check": "question",
                "detail": "start with the client's question as a # heading",
            }
        )
    elif not tree["question"].endswith("?"):
        problems.append(
            {
                "severity": "warning",
                "check": "question",
                "detail": "the heading should be a question",
            }
        )
    elif not re.search(r"\d", tree["question"]):
        problems.append(
            {
                "severity": "warning",
                "check": "question",
                "detail": "the question has no number or time frame to aim at",
            }
        )
    walk(tree["branches"], [], 1)
    for text, count in seen.items():
        if count > 1:
            problems.append(
                {
                    "severity": "warning",
                    "check": "duplicate",
                    "detail": f"'{text}' appears {count} times",
                }
            )
    if len(leaves) > max_leaves:
        problems.append(
            {
                "severity": "warning",
                "check": "size",
                "detail": f"{len(leaves)} leaves; more than {max_leaves} is hard to staff",
            }
        )
    requests: dict[str, list[int]] = {}
    plan = []
    for i, leaf in enumerate(leaves, start=1):
        items = [r.strip() for r in leaf["data"].split(",") if r.strip()]
        public = bool(items) and all(
            re.search(r"10-K|filing|public|SEC|benchmark", r, re.I) for r in items
        )
        plan.append(
            {
                "n": i,
                "branch": leaf["branch"],
                "question": leaf["text"],
                "analysis": leaf["analysis"],
                "data": leaf["data"],
                "week": 1 if public else 2,
            }
        )
        for request in (r.strip() for r in leaf["data"].split(",")):
            if request:
                requests.setdefault(request, []).append(i)
    return {
        "question": tree["question"],
        "leaves": len(leaves),
        "plan": plan,
        "data_requests": [{"request": r, "for_leaves": n} for r, n in requests.items()],
        "problems": problems,
        "ready": not any(p["severity"] == "blocker" for p in problems),
        "note": "Week 1: leaves that run on public data. Week 2: leaves that wait for client "
        "data. A manager still judges whether the branches are mutually exclusive and add up "
        "to the question.",
    }


def interview_guide(hypotheses: list[str]) -> str:
    """A guide skeleton: three questions per hypothesis, to adapt to the expert."""
    lines = [
        "# Expert interview guide",
        "",
        "Ask only about experience; never for confidential information about a current "
        "employer. Stop the call if it starts.",
        "",
        "## Opening",
        "",
        "- What was your role, and how long ago did you leave it?",
        "",
    ]
    for i, hypothesis in enumerate(hypotheses, start=1):
        lines += [
            f"## H{i}: {hypothesis}",
            "",
            "- What have you seen on this, in your own work?",
            "- Can you give an example, with a rough number?",
            "- What would make this wrong?",
            "",
        ]
    lines += ["## Closing", "", "- What should we have asked that we didn't?"]
    return "\n".join(lines) + "\n"


def check_synthesis(notes: dict[str, str], draft: str, hypotheses: list[str]) -> dict[str, Any]:
    """Every quote verbatim in the notes; every hypothesis with a verdict and a quote."""
    corpus = _normalize("\n".join(notes.values()))
    problems: list[dict[str, str]] = []
    quotes = [m.group(1) for m in QUOTE.finditer(draft)]
    for quote in quotes:
        if _normalize(quote) not in corpus:
            problems.append({"check": "quote", "detail": f'not in the notes: "{quote[:80]}"'})
    sections = re.split(r"(?m)^#+\s*", draft)
    for i in range(1, len(hypotheses) + 1):
        label = f"H{i}"
        part = next((s for s in sections if s.startswith(label)), "")
        if not part:
            problems.append({"check": "coverage", "detail": f"{label} has no section"})
            continue
        if not any(v in part.lower() for v in VERDICTS):
            problems.append(
                {"check": "verdict", "detail": f"{label} has no verdict ({', '.join(VERDICTS)})"}
            )
        if not QUOTE.search(part):
            problems.append({"check": "evidence", "detail": f"{label} quotes no interview"})
    return {
        "quotes": len(quotes),
        "interviews": len(notes),
        "problems": problems,
        "passed": not problems,
    }
