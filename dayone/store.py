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


def save_filing_text(run_id: str, name: str, text: str, root: Path | None = None) -> None:
    """Keep verbatim filing text (an 8-K section, a search hit's paragraph) with the run,
    so verify_pack can check quotes taken from it."""
    if not re.match(r"^[\w.-]{1,120}$", name):
        raise ValueError(f"bad file name: {name!r}")
    folder = run_dir(run_id, root) / "evidence" / "filings"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.txt").write_text(text, encoding="utf-8")


def load_evidence(run_id: str, root: Path | None = None) -> tuple[dict[str, Any], str]:
    """All evidence fetched for a run, and the combined filing text quotes are checked against."""
    folder = run_dir(run_id, root, create=False) / "evidence"
    if not folder.exists():
        return {}, ""
    payloads = {
        p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))
    }
    corpus = "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*.txt")))
    return payloads, corpus


def save_extra(run_id: str, name: str, data: dict[str, Any], root: Path | None = None) -> None:
    """Save an add-on result next to the run, such as crosscheck.json or robustness.json."""
    path = run_dir(run_id, root) / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def load_extra(run_id: str, name: str, root: Path | None = None) -> dict[str, Any] | None:
    path = run_dir(run_id, root, create=False) / f"{name}.json"
    if not path.exists():
        return None
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


STUDY_KINDS = frozenset(
    {
        "radar",
        "proof",
        "atlas",
        "scan",
        "kickoff",
        "value",
        "baseline",
        "meeting",
        "synergy",
        "headcount",
        "frames",
        "gate",
        "intake",
        "case",
        "levers",
        "graph",
        "plan",
        "interviews",
        "tenders",
    }
)


def study_dir(kind: str, study_id: str, root: Path | None = None, create: bool = True) -> Path:
    """Folder for a study that isn't one benchmark run: a radar watch, a Promise vs. Proof
    study, a sector atlas. Kind and ID are validated, so they can't escape the folder."""
    if kind not in STUDY_KINDS or not RUN_ID.match(study_id):
        raise ValueError(f"not a valid study: {kind!r} {study_id!r}")
    path = (root or default_data_dir()) / "studies" / kind / study_id
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def save_study(
    kind: str,
    study_id: str,
    report: dict[str, Any],
    texts: dict[str, str] | None = None,
    root: Path | None = None,
) -> Path:
    """Save a study's result and the verbatim filing text its quotes come from."""
    folder = study_dir(kind, study_id, root)
    (folder / "result.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    if texts:
        quotes = folder / "texts"
        quotes.mkdir(exist_ok=True)
        for name, text in texts.items():
            if re.match(r"^[\w.-]{1,120}$", name):
                (quotes / f"{name}.txt").write_text(text, encoding="utf-8")
    return folder


def load_study(kind: str, study_id: str, root: Path | None = None) -> tuple[dict[str, Any], str]:
    """A saved study and the combined text its quotes are checked against."""
    folder = study_dir(kind, study_id, root, create=False)
    path = folder / "result.json"
    if not path.exists():
        raise FileNotFoundError(f"no saved {kind} study {study_id}")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    corpus = "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*.txt")))
    return report, corpus
