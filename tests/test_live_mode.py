"""Live-mode tests: only the refusal paths are tested.

Live mode has never called a real API in this repo.
"""

from __future__ import annotations

import pytest

from enterprise_data.agent import EnterpriseDataAgent
from enterprise_data.reasoner import LiveReasoner


def test_live_mode_refuses_without_api_key(monkeypatch, clean_case):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    agent = EnterpriseDataAgent(mode="live")
    with pytest.raises(RuntimeError, match="no ANTHROPIC_API_KEY"):
        agent.run(clean_case, approve_draft=True, approve_publish=False)


def test_live_mode_refuses_unknown_model(monkeypatch, clean_case):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    agent = EnterpriseDataAgent(mode="live", live_model="claude-opus-9-9")
    with pytest.raises(RuntimeError, match="not in the priced-model table"):
        agent.run(clean_case, approve_draft=True, approve_publish=False)


def test_live_reasoner_parse():
    assert LiveReasoner._parse("The decision is PROPOSE.") == "PROPOSE"
    assert LiveReasoner._parse("hold") == "HOLD"
    with pytest.raises(RuntimeError, match="unparseable"):
        LiveReasoner._parse("maybe")
