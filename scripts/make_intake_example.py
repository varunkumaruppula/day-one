"""Made-up trial balance and reported P&L for the intake checker.

Example Co. is a fictional company; every account and number is invented. Planted
problems: an account the rules can't map, a duplicated account, a credit sitting in an
expense account, and G&A that doesn't tie to the reported P&L.

Run: uv run python scripts/make_intake_example.py
"""

from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "examples" / "intake"

ACCOUNTS = [
    ("4000", "Subscription revenue", 820_000_000),
    ("4100", "Professional services income", 180_000_000),
    ("5000", "Hosting and cloud infrastructure", 120_000_000),
    ("5100", "Customer support salaries", 60_000_000),
    ("6000", "Sales salaries and commissions", 190_000_000),
    ("6100", "Advertising and lead generation", 70_000_000),
    ("6200", "Trade shows and sponsorships", 15_000_000),
    ("7000", "Engineering salaries", 150_000_000),
    ("7100", "Product design contractors", 25_000_000),
    ("8000", "Office rent and utilities", 30_000_000),
    ("8100", "Legal and audit fees", 12_000_000),
    ("8200", "Finance salaries", 18_000_000),
    ("8300", "Human resources", 9_000_000),
    ("8400", "Insurance", 4_000_000),
    ("8400", "Insurance", 4_000_000),  # planted: duplicated row
    ("8500", "Strategic initiatives pool", 6_000_000),  # planted: no rule maps it
    ("8600", "Travel and entertainment", -1_500_000),  # planted: a credit in an expense account
    ("9000", "Interest expense", 8_000_000),
    ("9100", "Income tax expense", 20_000_000),
]

REPORTED = [  # the P&L in the annual report (made up)
    ("revenue", 1_000_000_000),
    ("cost_of_revenue", 180_000_000),
    ("sm", 275_000_000),
    ("rd", 175_000_000),
    ("ga", 70_000_000),  # planted: the extract's G&A is short of this
    ("operating_income", 300_000_000),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "trial_balance.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["account_id", "account_name", "amount_usd"])
        writer.writerows(ACCOUNTS)
    with open(OUT / "reported_pl.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["line", "amount_usd"])
        writer.writerows(REPORTED)
    print(f"wrote {OUT / 'trial_balance.csv'} and {OUT / 'reported_pl.csv'} (made-up data)")


if __name__ == "__main__":
    main()
