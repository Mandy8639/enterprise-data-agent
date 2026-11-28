"""Tool tests: erp_search, sql_check, answer_draft."""

from __future__ import annotations

import pytest

from enterprise_data.packet import case_from_dict, record_from_dict
from enterprise_data.tools import (
    answer_draft,
    erp_search,
    eval_search,
    fitting_records,
    sql_check,
)
from tests.conftest import case_dict, record_dict


def _clean_case():
    return case_from_dict(case_dict(records=[record_dict("T-HR-01"), record_dict("APR-01")]))


def test_erp_search_matches_clean():
    matches = erp_search(_clean_case())
    assert [m.record.id for m in matches] == ["T-HR-01"]
    assert matches[0].source == "T-HR-01"


def test_erp_search_excludes_other_requester():
    case = case_from_dict(case_dict(records=[record_dict("T-HR-03")], requester_id="REQ-02"))
    assert erp_search(case) == []


def test_erp_search_excludes_other_domain():
    case = case_from_dict(case_dict(records=[record_dict("T-FIN-01")], domain="hr"))
    assert erp_search(case) == []


def test_erp_search_excludes_duplicate():
    case = case_from_dict(case_dict(records=[record_dict("D001")]))
    assert erp_search(case) == []


def test_erp_search_excludes_unknown_freshness():
    case = case_from_dict(case_dict(records=[record_dict("T-HR-04")]))
    assert erp_search(case) == []


def test_erp_search_excludes_unknown_schema():
    case = case_from_dict(case_dict(records=[record_dict("T-FIN-06")], domain="finance"))
    assert erp_search(case) == []


def test_erp_search_excludes_stale():
    case = case_from_dict(case_dict(records=[record_dict("T-HR-01", freshness_days=9)]))
    assert erp_search(case) == []


def test_erp_search_sorted_freshest_first():
    case = case_from_dict(case_dict(records=[record_dict("T-HR-02"), record_dict("T-HR-01")]))
    matches = erp_search(case)
    assert [m.record.id for m in matches] == ["T-HR-01", "T-HR-02"]


def test_eval_search_by_keyword():
    case = _clean_case()
    asset = record_from_dict(record_dict("T-HR-01"))
    results = eval_search(case, asset)
    # Both aggregate evals on T-HR-01 match; EV-01 sorts first (lower
    # complexity). EV-21 is untested but not forbidden for this asset.
    assert [r.id for r in results] == ["EV-01", "EV-21"]


def test_eval_search_no_keyword_all():
    case = case_from_dict(
        case_dict(
            request_text="Tell me about the Employees table.",
            records=[record_dict("T-HR-01")],
        )
    )
    asset = record_from_dict(record_dict("T-HR-01"))
    results = eval_search(case, asset)
    assert [r.id for r in results] == ["EV-02", "EV-01", "EV-21"]


def test_eval_search_excludes_untested_when_forbidden():
    case = case_from_dict(
        case_dict(
            request_text="How many active employees do we have?",
            records=[record_dict("T-HR-01")],
        )
    )
    asset = record_from_dict(record_dict("T-HR-01", restrictions=["no untested evals"]))
    results = eval_search(case, asset)
    assert all(r.tested for r in results)
    assert "EV-21" not in [r.id for r in results]


def test_sql_check_plan():
    check = sql_check(_clean_case())
    assert check.safe is True
    assert check.approval_id == "APR-01"
    assert check.plan is not None
    assert check.plan.plan_id == "SQL-T-HR-01"
    assert check.plan.kind == "aggregate"
    assert check.plan.read_only is True
    assert check.plan.sources == ["T-HR-01"]


def test_sql_check_sql_is_select_only():
    check = sql_check(_clean_case())
    assert check.sql is not None
    assert check.sql.strip().upper().startswith("SELECT")
    for banned in ("INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE", "ALTER"):
        assert banned not in check.sql.upper()


def test_sql_check_contraindication_write():
    case = case_from_dict(
        case_dict(
            request_text="Update the Employees table with new hires.",
            records=[record_dict("T-HR-01"), record_dict("APR-01")],
        )
    )
    check = sql_check(case)
    assert check.safe is False
    assert check.plan is None
    assert check.sql is None
    assert len(check.contraindications) == 1


def test_sql_check_no_match_raises():
    case = case_from_dict(case_dict(records=[record_dict("T-FIN-01")], domain="hr"))
    with pytest.raises(ValueError, match="no governed record matches"):
        sql_check(case)


def test_answer_draft_fields():
    draft = answer_draft(_clean_case(), "T-HR-01")
    assert draft.answer_id == "T-HR-01"
    assert draft.status == "draft"
    assert draft.shared is False
    assert draft.sent is False
    assert draft.steward_message.sent is False
    assert draft.plan is not None
    assert draft.sql is not None
    assert draft.approval_id == "APR-01"
    assert len(draft.steps) >= 4


def test_answer_draft_rejects_unmatched():
    case = _clean_case()
    with pytest.raises(ValueError, match="not a confirmed match"):
        answer_draft(case, "T-HR-02")


def test_answer_draft_redacts_pii():
    case = case_from_dict(case_dict(records=[record_dict("T-HR-01"), record_dict("APR-01")]))
    draft = answer_draft(case, "T-HR-01")
    assert "hr-data@meridian.example" not in draft.summary
    assert "[EMAIL REDACTED]" in draft.summary
    assert "hr-data@meridian.example" not in draft.steward_message.body


def test_fitting_records():
    records = fitting_records("REQ-01", "hr", 7)
    ids = [r["id"] for r in records]
    assert "T-HR-01" in ids
    assert "T-FIN-01" not in ids
    assert all(r["freshness_days"] is not None for r in records)
