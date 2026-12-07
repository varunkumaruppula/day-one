"""Shared fixtures. Everything here runs offline, from snapshots of real SEC data."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from dayone.method import load_method
from dayone.service import DayOne

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
CRM_RUN = "962b6476e7e3"


class FakeSec:
    """Serves snapshot files instead of calling sec.gov."""

    requests_made = 0
    cache_hits = 0

    def tickers(self) -> dict[str, Any]:
        return json.loads((FIXTURES / "tickers.json").read_text(encoding="utf-8"))

    def submissions(self, cik: int) -> dict[str, Any]:
        return self._by_cik("submissions", cik)

    def companyfacts(self, cik: int) -> dict[str, Any]:
        return self._by_cik("companyfacts", cik)

    def _by_cik(self, kind: str, cik: int) -> dict[str, Any]:
        for ticker, info in self.tickers().items():
            if info["cik"] == cik:
                return json.loads((FIXTURES / kind / f"{ticker}.json").read_text(encoding="utf-8"))
        raise KeyError(cik)


@pytest.fixture(scope="session")
def method():
    return load_method(ROOT / "method")


@pytest.fixture
def app(tmp_path, method):
    return DayOne(sec=FakeSec(), method=method, root=tmp_path)  # type: ignore[arg-type]


@pytest.fixture(scope="session")
def crm_result() -> dict[str, Any]:
    return json.loads((ROOT / "examples" / "crm" / "benchmark.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def crm_memo() -> str:
    return (ROOT / "examples" / "crm" / "memo.md").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def crm_corpus() -> str:
    return (ROOT / "examples" / "crm" / "evidence" / "CRM.mda.txt").read_text(encoding="utf-8")


@pytest.fixture
def stored_run(tmp_path) -> Path:
    """The real CRM run, copied into a temporary data folder."""
    target = tmp_path / "runs" / CRM_RUN
    shutil.copytree(ROOT / "examples" / "crm", target)
    return tmp_path


def facts_doc(entries: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Build a minimal companyfacts document from {tag: [entry, ...]}."""
    return {"facts": {"us-gaap": {tag: {"units": {"USD": rows}} for tag, rows in entries.items()}}}


def entry(
    val: float,
    start: str,
    end: str,
    filed: str,
    form: str = "10-K",
    accn: str = "0000000000-24-000001",
    fy: int = 2024,
) -> dict[str, Any]:
    return {
        "val": val,
        "start": start,
        "end": end,
        "filed": filed,
        "form": form,
        "accn": accn,
        "fy": fy,
        "fp": "FY",
    }
