"""The MCP server, exercised through a real MCP client in memory."""

import pytest
from fastmcp import Client

from dayone import server

EXPECTED_TOOLS = {
    "resolve_company",
    "propose_peers",
    "run_benchmark",
    "get_evidence",
    "get_method",
    "verify_pack",
    "get_report_link",
    "crosscheck_numbers",
    "peer_robustness",
    "cost_actions",
    "search_filings",
    "turning_points",
    "promise_vs_proof",
    "verify_brief",
    "check_deck",
    "value_at_stake",
    "fair_baseline",
    "meeting_brief",
    "scan_filings",
    "benchmark_question",
    "restructuring_atlas",
    "value_assurance",
    "check_intake",
    "ai_savings_map",
    "practice_case",
    "quality_gate",
    "company_graph",
    "check_method",
    "check_issue_tree",
    "interview_guide",
    "check_synthesis",
    "public_sector_scout",
    "kickoff_pack",
}


@pytest.fixture
def wired(app, stored_run, monkeypatch):
    app.root = stored_run
    monkeypatch.setattr(server, "_service", app)
    return server.mcp


async def test_every_tool_is_listed_and_read_only(wired):
    async with Client(wired) as mcp:
        tools = {t.name: t for t in await mcp.list_tools()}
    assert set(tools) == EXPECTED_TOOLS
    assert all(t.annotations.read_only_hint for t in tools.values())


async def test_verify_pack_over_mcp(wired, crm_memo):
    async with Client(wired) as mcp:
        result = await mcp.call_tool("verify_pack", {"run_id": "962b6476e7e3", "draft": crm_memo})
    assert result.data["passed"] is True


async def test_run_benchmark_returns_citable_keys(wired):
    async with Client(wired) as mcp:
        result = await mcp.call_tool(
            "run_benchmark",
            {"target": "CRM", "peers": ["ADBE", "NOW", "WDAY", "INTU", "ADSK", "HUBS", "DDOG"]},
        )
    data = result.data
    row = next(r for r in data["table"] if r["metric"] == "sm_pct")
    assert row["target"]["key"] == "stats.p0.sm_pct.target"
    assert data["run_id"] == "962b6476e7e3"


async def test_method_is_served_from_markdown(wired):
    async with Client(wired) as mcp:
        result = await mcp.call_tool("get_method", {"section": "sizing"})
    assert "Addressable share" in result.data["text"]
