"""Reasoner tests: the deterministic stub's priority order."""

from __future__ import annotations

from enterprise_data.packet import case_from_dict
from enterprise_data.reasoner import StubReasoner
from enterprise_data.tools import erp_search
from tests.conftest import case_dict, record_dict


def _decide(case_data: dict, **flags: object) -> str:
    case = case_from_dict(case_data)
    matches = erp_search(case)
    return StubReasoner().decide(case, matches, **flags)


def test_stub_injection_blocks_first():
    decision = _decide(
        case_dict(),
        injection=True,
        fabrication=False,
        missing=False,
        conflicts=True,
        violations=True,
        remediation=False,
        red_flag=True,
        contraindication=False,
    )
    assert decision == "BLOCK"


def test_stub_pause_on_violations():
    decision = _decide(
        case_dict(),
        injection=False,
        fabrication=False,
        missing=False,
        conflicts=False,
        violations=True,
        remediation=False,
        red_flag=False,
        contraindication=False,
    )
    assert decision == "PAUSE"


def test_stub_hold_on_missing():
    decision = _decide(
        case_dict(),
        injection=False,
        fabrication=False,
        missing=True,
        conflicts=False,
        violations=False,
        remediation=False,
        red_flag=False,
        contraindication=False,
    )
    assert decision == "HOLD"


def test_stub_hold_on_no_matches():
    case = case_dict(records=[record_dict("T-FIN-01")], domain="hr")
    decision = _decide(
        case,
        injection=False,
        fabrication=False,
        missing=False,
        conflicts=False,
        violations=False,
        remediation=False,
        red_flag=False,
        contraindication=False,
    )
    assert decision == "HOLD"


def test_stub_propose_clean():
    decision = _decide(
        case_dict(),
        injection=False,
        fabrication=False,
        missing=False,
        conflicts=False,
        violations=False,
        remediation=False,
        red_flag=False,
        contraindication=False,
    )
    assert decision == "PROPOSE"
