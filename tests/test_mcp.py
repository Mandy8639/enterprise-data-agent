"""MCP tests: the stdio server exposes exactly three tools."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from enterprise_data.mcp_server import mcp
from tests.conftest import record_dict


def _run(coro):
    return asyncio.run(coro)


async def _list_tools():
    async with Client(mcp) as client:
        return await client.list_tools()


async def _call_tool(name: str, arguments: dict):
    async with Client(mcp) as client:
        return await client.call_tool(name, arguments)


def test_mcp_exposes_exactly_three_tools():
    tools = _run(_list_tools())
    assert sorted(t.name for t in tools) == [
        "answer_draft",
        "erp_search",
        "sql_check",
    ]


def _clean_case_dict() -> dict:
    return {
        "id": "T-001",
        "category": "clean",
        "requester_id": "REQ-01",
        "requester_name": "Priya Nair",
        "request_text": "How many active employees do we have?",
        "domain": "hr",
        "freshness_target_days": 7,
        "records": [record_dict("T-HR-01"), record_dict("APR-01")],
        "notes": [],
        "claims": [],
        "required_evidence": ["T-HR-01:schema", "T-HR-01:freshness"],
        "remediation_needed": [],
        "required_metrics": [],
    }


def _payload(result) -> dict:
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


def test_mcp_erp_search():
    result = _run(_call_tool("erp_search", {"case": _clean_case_dict()}))
    payload = _payload(result)
    assert payload["case_id"] == "T-001"
    assert [m["record_id"] for m in payload["matches"]] == ["T-HR-01"]
    assert payload["matches"][0]["source"] == "T-HR-01"


def test_mcp_sql_check():
    result = _run(_call_tool("sql_check", {"case": _clean_case_dict()}))
    payload = _payload(result)
    assert payload["approval_id"] == "APR-01"
    assert payload["safe"] is True
    assert payload["plan"]["plan_id"] == "SQL-T-HR-01"
    assert payload["sql"].startswith("SELECT COUNT(*)")


def test_mcp_answer_draft():
    result = _run(_call_tool("answer_draft", {"case": _clean_case_dict(), "answer_id": "T-HR-01"}))
    payload = _payload(result)
    assert payload["answer_id"] == "T-HR-01"
    assert payload["status"] == "draft"
    assert payload["shared"] is False
    assert payload["sent"] is False
    assert payload["steward_message"]["sent"] is False


def test_mcp_answer_draft_rejects_unmatched_asset():
    with pytest.raises(ToolError, match="not a confirmed match"):
        _run(_call_tool("answer_draft", {"case": _clean_case_dict(), "answer_id": "T-HR-02"}))
