"""Load the method from Markdown files that domain experts own.

Experts edit plain Markdown tables in ``method/``. This module parses them, and the
engine applies them exactly, so changing the method never means touching Python.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DERIVED_NAMES = {"other_opex": "Other operating items", "opex": "Total operating expenses"}
METHOD_SECTIONS = (
    "taxonomy",
    "sizing",
    "peers",
    "hypotheses",
    "data_requests",
    "interview_guide",
    "radar",
    "proof",
    "value",
    "kickoff",
    "levers",
    "intake",
    "stake",
    "baseline",
    "meeting",
    "scanners",
    "synergy",
    "gate",
    "tenders",
)


@dataclass(frozen=True)
class Bucket:
    key: str
    name: str
    tags: list[str]
    role: str  # revenue | cost | subtotal | memo


@dataclass(frozen=True)
class SizingRule:
    key: str
    sized: bool
    share: float


@dataclass
class Method:
    version: str
    buckets: dict[str, Bucket]
    sizing: dict[str, SizingRule]
    params: dict[str, float]
    peer_sets: dict[str, list[str]]
    texts: dict[str, str] = field(default_factory=dict)

    def name(self, key: str) -> str:
        key = key.removesuffix("_pct")
        bucket = self.buckets.get(key)
        return bucket.name if bucket else DERIVED_NAMES.get(key, key)


def default_method_dir() -> Path:
    env = os.environ.get("DAYONE_METHOD_DIR")
    return Path(env) if env else Path(__file__).resolve().parent.parent / "method"


def parse_tables(markdown: str) -> list[list[dict[str, str]]]:
    """Every Markdown table in a document, as a list of rows keyed by header."""
    tables: list[list[dict[str, str]]] = []
    lines = [line.strip() for line in markdown.splitlines()]
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and set(lines[i + 1]) <= set("|-: "):
            headers = [_cell(c) for c in lines[i].strip("|").split("|")]
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                cells = [_cell(c) for c in lines[i].strip("|").split("|")]
                rows.append(dict(zip(headers, cells, strict=False)))
                i += 1
            tables.append(rows)
        else:
            i += 1
    return tables


def _cell(text: str) -> str:
    return text.strip().strip("`").strip()


def _percent(text: str) -> float:
    text = text.strip()
    return float(text.rstrip("%")) / 100 if text.endswith("%") else float(text)


def load_method(method_dir: str | Path | None = None) -> Method:
    root = Path(method_dir) if method_dir else default_method_dir()
    texts = {
        s: (root / f"{s}.md").read_text(encoding="utf-8")
        for s in METHOD_SECTIONS
        if (root / f"{s}.md").exists()
    }

    buckets: dict[str, Bucket] = {}
    for row in parse_tables(texts["taxonomy"])[0]:
        tags = [t.strip().strip("`") for t in row["XBRL tags, in order of preference"].split(",")]
        buckets[row["Key"]] = Bucket(row["Key"], row["Bucket"], [t for t in tags if t], row["Role"])

    sizing_tables = parse_tables(texts["sizing"])
    sizing = {
        row["Key"]: SizingRule(
            row["Key"],
            row["Sized on day one?"].lower().startswith("y"),
            _percent(row["Addressable share"])
            if row["Addressable share"] not in ("", "-")
            else 0.0,
        )
        for row in sizing_tables[0]
    }
    params = {row["Parameter"]: _percent(row["Value"]) for row in sizing_tables[1]}

    peer_sets = {
        row["Set"]: [t.strip().upper() for t in row["Tickers"].split(",") if t.strip()]
        for row in parse_tables(texts["peers"])[0]
    }
    version = (
        (root / "VERSION").read_text(encoding="utf-8").strip()
        if (root / "VERSION").exists()
        else "0"
    )
    return Method(version, buckets, sizing, params, peer_sets, texts)
