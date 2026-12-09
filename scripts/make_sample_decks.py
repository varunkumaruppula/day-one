"""Build the Deck Proof examples.

1. sample_deck.pptx: a made-up company ("Example Co.") with planted errors, so you can see
   each check fire. Every slide says it is made up.
2. crm_from_run.pptx: three slides written from the real Salesforce run in examples/crm,
   which pass Deck Proof against that run.
3. crm_one_planted_error.pptx: the same deck with one wrong number, labeled as a test copy.

Run: uv run python scripts/make_sample_decks.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "examples" / "deckproof"
MADE_UP = "Made-up sample with planted errors. Example Co. is not a real company."


def _text_slide(deck, title: str, lines: list[str]) -> None:
    slide = deck.slides.add_slide(deck.slide_layouts[5])  # title only
    slide.shapes.title.text = title
    box = slide.shapes.add_textbox(Inches(0.7), Inches(1.6), Inches(8.6), Inches(4.5))
    frame = box.text_frame
    frame.word_wrap = True
    for i, line in enumerate(lines):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.text = line
        para.font.size = Pt(18 if not line.startswith(("Source:", "Made-up")) else 11)


def made_up_deck() -> Path:
    deck = Presentation()
    first = deck.slides.add_slide(deck.slide_layouts[0])
    first.shapes.title.text = "Example Co.: cost diagnostic"
    first.placeholders[1].text = MADE_UP
    _text_slide(
        deck,
        "Revenue and margin",
        [
            "Revenue grew 12% from $1,000M in 2024 to $1,150M in 2025.",  # planted: it's 15%
            "Operating margin was 18.0% in 2025.",
            "Source: Example Co. annual report (made up).",
            MADE_UP,
        ],
    )
    table_slide = deck.slides.add_slide(deck.slide_layouts[5])
    table_slide.shapes.title.text = "Cost lines"
    rows = [
        ["Cost line ($M)", "2024", "2025"],
        ["S&M", "300", "320"],
        ["R&D", "200", "210"],
        ["G&A", "150", "160"],
        ["Total", "650", "700"],  # planted: 2025 adds up to 690
    ]
    shape = table_slide.shapes.add_table(5, 3, Inches(0.7), Inches(1.6), Inches(6), Inches(2.5))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            shape.table.cell(r, c).text = value
    note = table_slide.shapes.add_textbox(Inches(0.7), Inches(4.6), Inches(8), Inches(1))
    note.text_frame.text = "Source: Example Co. annual report (made up)."
    note.text_frame.add_paragraph().text = MADE_UP
    _text_slide(
        deck,
        "Where the gap is",
        [
            "Revenue of $1,200M in 2025 sets the base for sizing.",  # planted: $1,150M on slide 2
            "Operating margin was 17.0% in 2025.",  # planted: 18.0% on slide 2
            MADE_UP,  # planted: no source line on this slide
        ],
    )
    pie_slide = deck.slides.add_slide(deck.slide_layouts[5])
    pie_slide.shapes.title.text = "Cost mix 2025"
    data = CategoryChartData()
    data.categories = ["S&M", "R&D", "G&A"]
    data.add_series("Share of core cost (%)", (45, 30, 20))  # planted: adds up to 95%
    pie_slide.shapes.add_chart(
        XL_CHART_TYPE.PIE, Inches(1), Inches(1.5), Inches(5), Inches(4), data
    )
    note = pie_slide.shapes.add_textbox(Inches(6.2), Inches(5.6), Inches(3.5), Inches(1))
    note.text_frame.text = "Source: Example Co. annual report (made up)."
    note.text_frame.add_paragraph().text = MADE_UP
    _text_slide(
        deck,
        "Five-year view",
        [
            # correct on purpose: (1,150 / 820) ^ (1/5) - 1 = 7.0%
            "Revenue reached $1,150M in 2025, a 7.0% CAGR from $820M in 2020 to $1,150M in 2025.",
            "Source: Example Co. annual reports (made up).",
            MADE_UP,
        ],
    )
    path = OUT / "sample_deck.pptx"
    deck.save(str(path))
    with open(OUT / "sample_sources.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "year", "value", "unit"])
        writer.writerow(["revenue", "2025", "1150000000", "usd"])
        writer.writerow(["operating margin", "2025", "18.0", "pct"])
    return path


def crm_decks() -> list[Path]:
    run = json.loads((ROOT / "examples" / "crm" / "benchmark.json").read_text(encoding="utf-8"))
    sm = run["stats"]["p0"]["sm_pct"]
    lines = run["sizing"]["lines"]
    run_id = run["meta"]["run_id"]
    sm_usd = lines["sm"]["conservative_usd"]
    cor_usd = lines["cost_of_revenue"]["conservative_usd"]
    label = "Draft for consultant review. Not investment advice. Public SEC data only."
    paths = []
    for name, gap_text in (
        ("crm_from_run.pptx", f"{sm['gap_pts']:.1f} points"),
        ("crm_one_planted_error.pptx", f"{sm['gap_pts'] + 1:.1f} points"),
    ):
        deck = Presentation()
        first = deck.slides.add_slide(deck.slide_layouts[0])
        first.shapes.title.text = "Salesforce: day-one cost view"
        subtitle = (
            label if name == "crm_from_run.pptx" else f"{label} Test copy with one planted error."
        )
        first.placeholders[1].text = subtitle
        _text_slide(
            deck,
            "Sales and marketing is the biggest gap",
            [
                f"Sales and marketing is {sm['target'] * 100:.1f}% of revenue, against a peer "
                f"median of {sm['median'] * 100:.1f}%: a gap of {gap_text}.",
                f"Source: SEC filings, Day-One run {run_id}.",
            ],
        )
        _text_slide(
            deck,
            "What it could be worth",
            [
                f"Conservative sizing: about ${sm_usd / 1e9:.1f} billion in sales and "
                f"marketing and ${cor_usd / 1e9:.1f} billion in cost of revenue.",
                f"Source: SEC filings, Day-One run {run_id}; method/sizing.md.",
            ],
        )
        path = OUT / name
        deck.save(str(path))
        paths.append(path)
    return paths


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for made in [made_up_deck(), *crm_decks()]:
        print(f"wrote {made.relative_to(ROOT)}")
