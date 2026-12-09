"""Company knowledge graph built from saved runs and studies."""

import pytest

from dayone.graph import build_graph, neighborhood
from dayone.store import save_study
from tests.conftest import CRM_RUN


def test_graph_links_runs_and_studies(app, stored_run):
    app.root = stored_run
    save_study(
        "radar",
        "aaaaaaaaaaaa",
        {
            "companies": [
                {
                    "ticker": "CRM",
                    "name": "Salesforce",
                    "signals": [
                        {
                            "signal": "other_top_change",
                            "filed": "2026-08-05",
                            "quote": "q",
                            "url": "u",
                        }
                    ],
                }
            ]
        },
        None,
        stored_run,
    )
    save_study(
        "proof",
        "bbbbbbbbbbbb",
        {
            "kind": "cost",
            "programs": [
                {
                    "ticker": "CRM",
                    "filed": "2023-01-04",
                    "source": "8-K",
                    "verdict": "kept costs down",
                },
                {"ticker": "MMM", "filed": "2024-01-04", "source": "8-K", "verdict": "faded"},
            ],
        },
        None,
        stored_run,
    )
    graph = build_graph(stored_run)
    crm = neighborhood(graph, "CRM")
    assert {p["id"] for p in crm["peers"]} >= {"company:ADBE", "company:NOW"}
    assert crm["events"][0]["signal"] == "other_top_change"
    assert crm["programs"][0]["verdict"] == "kept costs down"
    assert any(m["metric"] == "sm_pct" for m in crm["metrics"])
    assert neighborhood(graph, "MMM")["programs"][0]["verdict"] == "faded"  # atlas-only company
    with pytest.raises(ValueError):
        neighborhood(graph, "ZZZZ")
    assert app.company_graph()["counts"]["company"] >= 8
    assert CRM_RUN in {m.get("run_id") for m in crm["metrics"]}
