"""MCP stdio server for the enterprise-data agent.

Exactly three tools, all read-only or draft-only:

- ``erp_search`` — governed tables and documents the requester may
  see, freshest first, for the case's domain only.
- ``sql_check`` — the allowlist-validated, read-only SQL draft and a
  Pydantic-validated structured query plan. Checks only.
- ``answer_draft`` — an answer draft with SQL, evidence, trace
  summary, and monitoring and pause playbook for a human data steward
  to approve. Draft only.

Run: ``python -m enterprise_data.mcp_server`` (after ``pip install -e .``).
"""

from __future__ import annotations

from fastmcp import FastMCP

from enterprise_data.tools import (
    answer_draft as _answer_draft,
    erp_search as _erp_search,
    read_case,
    sql_check as _sql_check,
)

mcp = FastMCP(name="enterprise-data-agent")


@mcp.tool()
def erp_search(case: dict) -> dict:
    """Governed tables and documents the requester may see, freshest
    first, for the case's domain only. Each match cites the record id it
    came from."""
    parsed = read_case(case)
    matches = _erp_search(parsed)
    return {
        "case_id": parsed.id,
        "matches": [
            {
                "record_id": match.record.id,
                "name": match.record.name,
                "kind": match.record.kind,
                "domain": match.record.domain,
                "stage": match.record.facts.get("stage"),
                "eval_score_pct": match.record.facts.get("eval_score_pct"),
                "accuracy_pct": match.record.facts.get("accuracy_pct"),
                "freshness_days": match.record.freshness_days,
                "source": match.source,
            }
            for match in matches
        ],
    }


@mcp.tool()
def sql_check(case: dict) -> dict:
    """The approval chain, fit-gap, risk, approvals, and a
    Pydantic-validated structured query plan plus the read-only SQL
    draft. Checks only: it changes no system and sends nothing."""
    parsed = read_case(case)
    check = _sql_check(parsed)
    return {
        "case_id": parsed.id,
        "approval_id": check.approval_id,
        "approval_name": check.approval_name,
        "contraindications": check.contraindications,
        "safe": check.safe,
        "plan": check.plan.model_dump() if check.plan is not None else None,
        "sql": check.sql,
    }


@mcp.tool()
def answer_draft(case: dict, answer_id: str) -> dict:
    """Draft an answer with SQL, evidence, trace summary, and monitoring
    and pause playbook for one matching record. Draft only: it publishes
    no answer, applies no production change, rolls nothing back, and
    messages no steward."""
    parsed = read_case(case)
    draft = _answer_draft(parsed, answer_id)
    return {
        "case_id": parsed.id,
        "answer_id": draft.answer_id,
        "domain": draft.domain,
        "requester_id": draft.requester_id,
        "summary": draft.summary,
        "plan": draft.plan.model_dump() if draft.plan is not None else None,
        "sql": draft.sql,
        "approval_id": draft.approval_id,
        "steps": draft.steps,
        "steward_message": {
            "to_steward": draft.steward_message.to_steward,
            "to_requester_id": draft.steward_message.to_requester_id,
            "purpose": draft.steward_message.purpose,
            "subject": draft.steward_message.subject,
            "body": draft.steward_message.body,
            "sent": draft.steward_message.sent,
        },
        "status": draft.status,
        "shared": draft.shared,
        "sent": draft.sent,
    }


if __name__ == "__main__":
    mcp.run()
