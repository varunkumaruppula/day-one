"""Company knowledge graph: one checked map of what the toolkit knows about each company.

It reads every saved run and study in the data folder and links them:

    company -peer_of-> company        (from benchmark runs)
    company -reports-> metric          (a ratio in a fiscal year, with its filing)
    company -had-> event               (turning points: new CEO, restructuring, ...)
    company -announced-> program       (cost programs and how they went)
    company -scored_in-> scan          (AI index, governance, tariffs, headcount)
    every node -source-> filing        (the SEC document it came from)

Any agent can ask for one company's neighborhood instead of re-running every tool, and
every fact keeps the link to where it came from.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _load(path: Path) -> dict[str, Any] | None:
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data
    except (OSError, json.JSONDecodeError):
        return None


def build_graph(root: Path) -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    def node(node_id: str, kind: str, **attrs: Any) -> str:
        nodes.setdefault(node_id, {"id": node_id, "kind": kind}).update(attrs)
        return node_id

    def edge(src: str, rel: str, dst: str, **attrs: Any) -> None:
        edges.append({"from": src, "rel": rel, "to": dst, **attrs})

    runs = sorted((root / "runs").glob("*/benchmark.json"), key=lambda p: p.stat().st_mtime)
    for path in runs:
        run = _load(path)
        if not run or "companies" not in run:
            continue
        run_id = run["meta"]["run_id"]
        for ticker, company in run["companies"].items():
            node(f"company:{ticker}", "company", name=company["name"], cik=company["cik"])
            latest = company["periods"][0]
            for metric, value in latest.get("ratios", {}).items():
                metric_id = node(
                    f"metric:{ticker}:{metric}:{latest['end']}",
                    "metric",
                    metric=metric,
                    value=value,
                    end=latest["end"],
                    run_id=run_id,
                )
                edge(f"company:{ticker}", "reports", metric_id)
            for key, source in latest.get("sources", {}).items():
                filing = node(
                    f"filing:{source['accn']}",
                    "filing",
                    url=source.get("url", ""),
                    form=source.get("form", ""),
                )
                edge(f"company:{ticker}", "source", filing, line=key)
        for peer in run["peers"]:
            edge(f"company:{run['target']}", "peer_of", f"company:{peer}", run_id=run_id)

    studies = root / "studies"
    for path in sorted(studies.glob("radar/*/result.json")):
        study = _load(path)
        for company in (study or {}).get("companies", []):
            ticker = company["ticker"]
            node(f"company:{ticker}", "company", name=company["name"])
            for i, signal in enumerate(company["signals"]):
                event = node(
                    f"event:{path.parent.name}:{ticker}:{i}",
                    "event",
                    signal=signal["signal"],
                    filed=signal["filed"],
                    quote=signal.get("quote", ""),
                    url=signal.get("url", ""),
                    study=path.parent.name,
                )
                edge(f"company:{ticker}", "had", event)
    for path in sorted(studies.glob("proof/*/result.json")):
        study = _load(path)
        for program in (study or {}).get("programs", []):
            ticker = program["ticker"]
            node(f"company:{ticker}", "company")
            pid = node(
                f"program:{ticker}:{program['filed']}:{program.get('source', '')}",
                "program",
                filed=program["filed"],
                source=program.get("source", ""),
                verdict=program["verdict"],
                url=program.get("url", ""),
                study=path.parent.name,
                promise=study.get("kind", "cost") if study else "cost",
            )
            edge(f"company:{ticker}", "announced", pid)
    for path in sorted(studies.glob("scan/*/result.json")):
        study = _load(path)
        if not study:
            continue
        for rank, company in enumerate(study.get("companies", []), start=1):
            node(f"company:{company['ticker']}", "company", name=company.get("name", ""))
            summary = {
                k: company[k]
                for k in ("index", "score", "covered_count", "employees", "missing")
                if k in company
            }
            scan = node(
                f"scan:{path.parent.name}:{company['ticker']}",
                "scan",
                scanner=study.get("scanner", ""),
                rank=rank,
                of=len(study["companies"]),
                study=path.parent.name,
                **summary,
            )
            edge(f"company:{company['ticker']}", "scored_in", scan)
    return {
        "nodes": list(nodes.values()),
        "edges": edges,
        "counts": {
            kind: sum(1 for n in nodes.values() if n["kind"] == kind)
            for kind in ("company", "metric", "event", "program", "scan", "filing")
        },
        "note": "Built from the saved runs and studies. Every fact links to its study or "
        "filing; rebuild after new runs.",
    }


def neighborhood(graph: dict[str, Any], ticker: str) -> dict[str, Any]:
    """Everything linked to one company, grouped by kind."""
    me = f"company:{ticker.upper()}"
    by_id = {n["id"]: n for n in graph["nodes"]}
    if me not in by_id:
        raise ValueError(f"{ticker} is not in the graph; run a tool on it first")
    out: dict[str, Any] = {
        "company": by_id[me],
        "peers": [],
        "metrics": [],
        "events": [],
        "programs": [],
        "scans": [],
        "filings": [],
    }
    for edge in graph["edges"]:
        if edge["from"] == me:
            target = by_id.get(edge["to"], {"id": edge["to"]})
            group = {
                "peer_of": "peers",
                "reports": "metrics",
                "had": "events",
                "announced": "programs",
                "scored_in": "scans",
                "source": "filings",
            }[edge["rel"]]
            if target not in out[group]:
                out[group].append(target)
        elif edge["rel"] == "peer_of" and edge["to"] == me:
            peer = by_id.get(edge["from"], {"id": edge["from"]})
            if peer not in out["peers"]:
                out["peers"].append(peer)
    out["events"].sort(key=lambda e: e.get("filed", ""), reverse=True)
    out["programs"].sort(key=lambda p: p.get("filed", ""), reverse=True)
    return out
