"""Run storage. A run is saved once, under an ID made from everything that shaped it."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .sec import default_data_dir

RUN_ID = re.compile(r"^[0-9a-f]{12}$")


def make_run_id(payload: dict[str, Any]) -> str:
    """Same target, peers, settings, method, engine and source filings: same ID."""
    blob = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def run_dir(run_id: str, root: Path | None = None, create: bool = True) -> Path:
    """Folder for one run. The ID is validated, so it can't be used to escape the folder."""
    if not RUN_ID.match(run_id):
        raise ValueError(f"not a valid run ID: {run_id!r}")
    path = (root or default_data_dir()) / "runs" / run_id
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def save_run(result: dict[str, Any], root: Path | None = None) -> Path:
    path = run_dir(result["meta"]["run_id"], root) / "benchmark.json"
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return path


def load_run(run_id: str, root: Path | None = None) -> dict[str, Any]:
    path = run_dir(run_id, root, create=False) / "benchmark.json"
    if not path.exists():
        raise FileNotFoundError(f"no run {run_id}; call run_benchmark first")
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def save_evidence(
    run_id: str, ticker: str, payload: dict[str, Any], mda: str, root: Path | None = None
) -> None:
    folder = run_dir(run_id, root) / "evidence"
    folder.mkdir(exist_ok=True)
    (folder / f"{ticker}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (folder / f"{ticker}.mda.txt").write_text(mda, encoding="utf-8")


def load_evidence(run_id: str, root: Path | None = None) -> tuple[dict[str, Any], str]:
    """All evidence fetched for a run, and the combined MD&A text quotes are checked against."""
    folder = run_dir(run_id, root, create=False) / "evidence"
    if not folder.exists():
        return {}, ""
    payloads = {
        p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))
    }
    corpus = "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.mda.txt")))
    return payloads, corpus
