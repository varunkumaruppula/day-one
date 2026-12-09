"""Made-up initiative tracker and monthly savings for Value Assurance.

Example Co. is a fictional company and every number here is invented. It has planted
problems so each flag shows: late, under-delivering, stalled and booked early.

Run: uv run python scripts/make_value_example.py
"""

from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "examples" / "value"

# id, initiative, lever, owner role, stage, in stage since, planned to reach L5, target ($)
TRACKER = [
    (
        "P1",
        "Consolidate packaging suppliers",
        "procurement",
        "Head of Procurement",
        "L5",
        "2026-06-01",
        "2026-06-30",
        4_000_000,
    ),
    (
        "P2",
        "Renegotiate freight contracts",
        "procurement",
        "Head of Logistics",
        "L5",
        "2026-05-15",
        "2026-06-30",
        3_000_000,
    ),  # planted: under-delivering
    (
        "P3",
        "Indirect spend policy",
        "procurement",
        "CFO office",
        "L3",
        "2026-08-01",
        "2027-03-31",
        2_500_000,
    ),
    (
        "G1",
        "Shared service center for finance",
        "g&a",
        "Controller",
        "L4",
        "2026-10-01",
        "2026-12-31",
        5_000_000,
    ),
    (
        "G2",
        "Close duplicate offices",
        "g&a",
        "COO office",
        "L2",
        "2026-07-01",
        "2026-11-30",
        2_000_000,
    ),  # planted: late and stalled
    (
        "G3",
        "Automate invoice matching",
        "g&a",
        "Controller",
        "L3",
        "2026-11-01",
        "2027-02-28",
        1_500_000,
    ),
    (
        "S1",
        "Sales coverage redesign",
        "s&m",
        "Chief Revenue Officer",
        "L1",
        "2026-11-15",
        "2027-06-30",
        6_000_000,
    ),
    (
        "S2",
        "Marketing agency roster cut",
        "s&m",
        "CMO office",
        "L5",
        "2026-09-01",
        "2026-09-30",
        1_800_000,
    ),
    (
        "S3",
        "Self-serve renewals with AI agents",
        "s&m",
        "Head of Customer Success",
        "L2",
        "2026-10-15",
        "2027-04-30",
        2_200_000,
    ),  # planted: booked early
    (
        "I1",
        "Cloud cost right-sizing",
        "it",
        "CIO office",
        "L5",
        "2026-04-01",
        "2026-04-30",
        3_500_000,
    ),
    (
        "I2",
        "Software license cleanup",
        "it",
        "CIO office",
        "L4",
        "2026-11-20",
        "2027-01-31",
        1_200_000,
    ),
    (
        "F1",
        "Sublease two floors",
        "facilities",
        "Head of Real Estate",
        "L0",
        "2026-09-01",
        "2027-09-30",
        1_000_000,
    ),  # planted: stalled
]

# monthly savings in the P&L, $ (made up)
ACTUALS = {
    "P1": [300_000, 320_000, 340_000, 340_000, 345_000, 350_000],
    "P2": [150_000, 160_000, 170_000, 165_000, 170_000, 175_000],  # 2.0M run rate vs 3.0M target
    "S2": [140_000, 150_000, 150_000, 152_000],
    "I1": [270_000, 280_000, 290_000, 300_000, 295_000, 300_000, 300_000, 305_000],
    "S3": [40_000, 45_000],  # recorded while still at L2
}
MONTHS = ["2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "initiatives.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "id",
                "initiative",
                "lever",
                "owner_role",
                "stage",
                "stage_since",
                "planned_l5",
                "target_usd",
            ]
        )
        writer.writerows(TRACKER)
    with open(OUT / "actuals.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "month", "savings_usd"])
        for ident, values in ACTUALS.items():
            for month, value in zip(MONTHS[-len(values) :], values, strict=True):
                writer.writerow([ident, month, value])
    print(f"wrote {OUT / 'initiatives.csv'} and {OUT / 'actuals.csv'} (made-up data)")


if __name__ == "__main__":
    main()
