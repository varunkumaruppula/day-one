"""Check a drafted pack against its run results before a person reads it.

Three rules, all deterministic:

1. Every percentage, dollar amount and point gap must match a number in the run results,
   within the rounding the draft itself uses. A source tag such as
   ``[r:stats.p0.sm_pct.median]`` right after a number makes the check exact.
2. Every quotation of six or more words must appear verbatim in the filing text that was
   fetched for the run.
3. A claim that the target has the "highest" or "lowest" value of a metric must match
   its rank in the peer set.
"""

from __future__ import annotations

import re
from typing import Any

TAG = re.compile(r"\[r:([A-Za-z0-9_.&\-]+)\]")
NUMBER = re.compile(
    r"(?P<usd>\$\s?(?P<usdv>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?"
    r"(?P<scale>billion|million|thousand|bn|b|m|k)?\b)"
    r"|(?P<pct>(?<![\w.$])(?P<pctv>-?\d+(?:\.\d+)?)\s?%)"
    r"|(?P<pts>(?<![\w.$])(?P<ptsv>-?\d+(?:\.\d+)?)\s?"
    r"(?:percentage\s+points?|points?|pts|pp)\b)",
    re.I,
)
QUOTE = re.compile(r"[\"“]([^\"”]{20,}?)[\"”]")
URL = re.compile(r"https?://\S+")
SCALE = {"billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}
PCT_FIELDS = {
    "median",
    "p25",
    "p75",
    "best_quartile",
    "min",
    "max",
    "target",
    "share",
    "target_pct",
    "median_pct",
    "best_pct",
    "stretch_share_of_line",
    "residual_pct",
}
PTS_FIELDS = {"gap_pts", "gap_to_best_pts"}
SUPERLATIVE = re.compile(r"\b(?:(second|third|fourth)[-\s])?(highest|lowest)\b")
ORDINALS = {"": 1, "second": 2, "third": 3, "fourth": 4}
METRIC_WORDS = {
    "sm_pct": ["sales and marketing", "s&m"],
    "ga_pct": ["general and administrative", "g&a"],
    "rd_pct": ["research and development", "r&d"],
    "sga_pct": ["sg&a", "selling, general and administrative"],
    "cost_of_revenue_pct": ["cost of revenue", "cost of sales"],
    "gross_margin_pct": ["gross margin"],
    "operating_margin_pct": ["operating margin"],
}


def _walk(node: Any, path: str = "") -> list[tuple[str, float]]:
    if isinstance(node, dict):
        return [item for k, v in node.items() for item in _walk(v, f"{path}.{k}" if path else k)]
    if isinstance(node, list):
        return [item for i, v in enumerate(node) for item in _walk(v, f"{path}.{i}")]
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        return [(path, float(node))]
    return []


def kind_of(path: str) -> str | None:
    """Unit of a value in the results: 'pct' (a fraction), 'usd' or 'pts'."""
    last = path.rsplit(".", 1)[-1]
    if ".ratios." in path or ".peers." in path or last.endswith("_pct") or last in PCT_FIELDS:
        return "pct"
    if ".values." in path or last.endswith("_usd"):
        return "usd"
    if last in PTS_FIELDS or last.endswith("_pts"):
        return "pts"
    return None


def number_universe(
    result: dict[str, Any], extra: dict[str, Any] | None = None
) -> dict[str, list[float]]:
    """Numbers a draft may state: the run's results plus saved add-on checks
    (such as the leave-one-peer-out ranges), each with its unit."""
    universe: dict[str, list[float]] = {"pct": [], "usd": [], "pts": []}
    scope: dict[str, Any] = {k: result[k] for k in ("companies", "stats", "sizing") if k in result}
    scope.update({k: v for k, v in (extra or {}).items() if v})
    for path, value in _walk(scope):
        kind = kind_of(path)
        if kind:
            universe[kind].append(value)
    # point changes the memo may state: target versus each peer, and the target over time
    for metric, st in result.get("stats", {}).get("p0", {}).items():
        if "target" in st:
            universe["pts"] += [(st["target"] - v) * 100 for v in st["peers"].values()]
            for idx in (1, 2):
                prior = result["stats"].get(f"p{idx}", {}).get(metric, {}).get("target")
                if prior is not None:
                    universe["pts"].append((st["target"] - prior) * 100)
    return universe


def resolve(result: dict[str, Any], key: str) -> Any:
    node: Any = result
    for part in key.split("."):
        if isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def _written(match: re.Match[str]) -> tuple[str, float, float]:
    """(kind, value in result units, tolerance) for a number as written in the draft."""
    if match.group("usd"):
        raw = match.group("usdv").replace(",", "")
        scale = SCALE.get((match.group("scale") or "").lower(), 1.0)
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        return "usd", float(raw) * scale, 0.5 * 10**-decimals * scale
    group = "pctv" if match.group("pct") else "ptsv"
    raw = match.group(group)
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    tolerance = 0.5 * 10**-decimals
    if match.group("pct"):
        return "pct", float(raw) / 100, tolerance / 100
    return "pts", float(raw), tolerance


def _close(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance * 1.0001 + 1e-12


def _normalize(text: str) -> str:
    """Quote marks are typography: a draft may write the filing's “Company” as ‘Company’
    inside its own quotation marks, so every quote mark compares equal."""
    text = re.sub(r"[“”\"‘’']", "'", text)
    text = text.replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", text).strip()


LABEL = "Draft for consultant review. Not investment advice."


def label_problems(draft: str) -> list[dict[str, str]]:
    """Every output carries the review label; a draft without it is not ready."""
    if "draft for consultant review" in draft.lower():
        return []
    return [{"type": "missing_label", "text": "", "detail": f'add "{LABEL}" at the top'}]


def check_draft(
    result: dict[str, Any], draft: str, corpus: str = "", extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Return every number, quote or ranking claim in `draft` that the run can't support."""
    problems: list[dict[str, str]] = []
    universe = number_universe(result, extra)
    quotes = list(QUOTE.finditer(draft))

    # 1) quotes, checked against the filing text and then removed from the number check
    normalized_corpus = _normalize(corpus)
    quotes_checked = 0
    for match in quotes:
        quote = match.group(1)
        if len(quote.split()) < 6:
            continue
        quotes_checked += 1
        fragments = [f.strip(" .,;") for f in re.split(r"…|\.\.\.", quote)]
        if not all(_normalize(f) in normalized_corpus for f in fragments if len(f.split()) >= 3):
            problems.append(
                {
                    "type": "quote_not_found",
                    "text": quote[:120],
                    "detail": "not verbatim in the filing text fetched for this run",
                }
            )
    text = draft
    for match in quotes:
        text = text.replace(match.group(0), " " * len(match.group(0)))
    text = URL.sub(lambda m: " " * len(m.group(0)), text)

    # 2) numbers
    numbers_checked = 0
    for match in NUMBER.finditer(text):
        kind, value, tolerance = _written(match)
        numbers_checked += 1
        after = text[match.end() : match.end() + 60]
        tag = TAG.match(after.lstrip())
        if tag and not NUMBER.search(after[: after.find("[r:")]):
            key = tag.group(1)
            target = resolve({**result, **(extra or {})}, key)
            expected_kind = kind_of(key)
            if not isinstance(target, (int, float)):
                problems.append(
                    {
                        "type": "unknown_key",
                        "text": match.group(0),
                        "detail": f"source key {key} is not in the run results",
                    }
                )
            elif expected_kind != kind or not _close(value, float(target), tolerance):
                problems.append(
                    {
                        "type": "tag_mismatch",
                        "text": match.group(0),
                        "detail": f"{key} is {target!r} in the run results",
                    }
                )
            continue
        if not any(_close(value, candidate, tolerance) for candidate in universe[kind]):
            problems.append(
                {
                    "type": "unsupported_number",
                    "text": match.group(0).strip(),
                    "detail": "no matching number in the run results",
                }
            )

    # 3) highest / lowest claims about the target ("highest", "second-lowest", ...)
    rankings_checked = 0
    target = result.get("target", "")
    name = result.get("companies", {}).get(target, {}).get("name", "")
    first_word = name.split()[0].lower().strip(",.") if name else ""
    stats = result.get("stats", {}).get("p0", {})
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        low = sentence.lower()
        claim = SUPERLATIVE.search(low)
        mentions_target = target.lower() in low or bool(first_word and first_word in low)
        if not claim or not mentions_target:
            continue
        metrics = [m for m, words in METRIC_WORDS.items() if any(w in low for w in words)]
        if len(metrics) != 1 or metrics[0] not in stats or "rank" not in stats[metrics[0]]:
            continue
        rankings_checked += 1
        st = stats[metrics[0]]
        place = ORDINALS.get(claim.group(1) or "", 1)
        expected = place if claim.group(2) == "highest" else st["of"] - place + 1
        if st["rank"] != expected:
            problems.append(
                {
                    "type": "ranking",
                    "text": sentence.strip()[:160],
                    "detail": f"{target} ranks {st['rank']} of {st['of']} on "
                    f"{metrics[0]} (1 = highest)",
                }
            )

    return {
        "passed": not problems,
        "checked": {
            "numbers": numbers_checked,
            "quotes": quotes_checked,
            "rankings": rankings_checked,
        },
        "problems": problems,
    }
