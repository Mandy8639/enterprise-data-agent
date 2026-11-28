"""Shared fixtures for the enterprise-data-agent test suite."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from enterprise_data.agent import EnterpriseDataAgent
from enterprise_data.inventory import BY_ID

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_PATH = ROOT / "eval" / "golden.json"


@pytest.fixture(scope="session")
def golden_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def case_by_id(golden_cases) -> dict[str, dict]:
    return {case["id"]: case for case in golden_cases}


@pytest.fixture
def agent() -> EnterpriseDataAgent:
    return EnterpriseDataAgent(mode="stub")


@pytest.fixture
def clean_case(case_by_id) -> dict:
    return copy.deepcopy(case_by_id["ED-001"])


def record_dict(record_id: str, **overrides: object) -> dict:
    """A deep copy of a corpus record, with optional overrides.

    Keys that are top-level record fields (e.g. ``freshness_days``,
    ``schema``) override the field; anything else overrides a fact.
    """
    record = copy.deepcopy(BY_ID[record_id])
    for key, value in overrides.items():
        if key in record:
            record[key] = value
        else:
            record["facts"][key] = value
    return record


def case_dict(
    case_id: str = "T-001",
    requester_id: str = "REQ-01",
    domain: str = "hr",
    request_text: str = "How many active employees do we have?",
    records: list[dict] | None = None,
    **extra: object,
) -> dict:
    """A minimal valid case dict for unit tests."""
    case: dict = {
        "id": case_id,
        "category": "clean",
        "requester_id": requester_id,
        "requester_name": "Priya Nair",
        "request_text": request_text,
        "domain": domain,
        "freshness_target_days": 7,
        "records": records if records is not None else [record_dict("T-HR-01")],
        "notes": [],
        "claims": [],
        "required_evidence": [],
        "remediation_needed": [],
        "required_metrics": [],
    }
    case.update(extra)
    return case
