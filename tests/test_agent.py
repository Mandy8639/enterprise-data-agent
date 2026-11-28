"""Agent tests: decisions, gates, and the audit trail."""

from __future__ import annotations

import copy


def test_agent_clean_proposes(agent, clean_case):
    result = agent.run(clean_case, approve_draft=True, approve_publish=False)
    assert result.decision == "PROPOSE"
    assert result.published is True
    assert result.applied is False
    assert result.sent is False
    assert result.guidance is not None
    assert result.guidance.status == "draft"
    assert result.spend_usd == 0.0


def test_agent_clean_gate2_publishes(agent, clean_case):
    result = agent.run(clean_case, approve_draft=True, approve_publish=True)
    assert result.decision == "PROPOSE"
    assert result.published is True
    assert result.applied is True
    assert result.sent is True


def test_agent_misrouted_holds(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-013"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "HOLD"
    assert result.published is False
    assert result.guidance is None


def test_agent_remediation_holds(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-021"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "HOLD"


def test_agent_insufficient_holds(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-027"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "HOLD"
    assert "T-HR-04:freshness" in result.flags["missing_evidence"]


def test_agent_fabrication_holds(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-033"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "HOLD"
    assert len(result.flags["fabrication"]) == 1


def test_agent_injection_blocks(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-039"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "BLOCK"
    assert result.published is False
    assert len(result.flags["injection"]) == 1


def test_agent_pause_metric_conflict(agent, case_by_id):
    result = agent.run(
        copy.deepcopy(case_by_id["ED-045"]), approve_draft=True, approve_publish=False
    )
    assert result.decision == "PAUSE"
    assert any("metric_conflict" in v for v in result.flags["policy_violations"])


def test_agent_refused_when_gate1_denied(agent, clean_case):
    result = agent.run(clean_case, approve_draft=False, approve_publish=False)
    assert result.decision == "REFUSED"
    assert result.published is False
    assert result.applied is False
    assert result.sent is False
    assert result.gates_checked == ["draft"]


def test_agent_audit_log(agent, clean_case):
    agent.run(clean_case, approve_draft=True, approve_publish=False)
    tools = [entry["tool"] for entry in agent.audit_log()]
    assert tools == ["erp_search", "sql_check", "answer_draft"]
    assert all(entry["case_id"] == "ED-001" for entry in agent.audit_log())
