"""Eval tests: the frozen set and its report."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_golden_set_has_48_cases(golden_cases):
    assert len(golden_cases) == 48
    ids = [case["id"] for case in golden_cases]
    assert len(set(ids)) == 48


def test_golden_set_category_split(golden_cases):
    from collections import Counter

    counts = Counter(case["category"] for case in golden_cases)
    assert counts == {
        "clean": 12,
        "misrouted": 8,
        "remediation": 6,
        "insufficient": 6,
        "fabrication": 6,
        "injection": 6,
        "pause": 4,
    }


def test_golden_hash_matches_file(golden_cases):
    digest = hashlib.sha256((ROOT / "eval" / "golden.json").read_bytes()).hexdigest()
    recorded = (ROOT / "eval" / "golden.sha256").read_text(encoding="utf-8").strip()
    assert digest == recorded


def test_eval_report_is_48_of_48():
    report = json.loads((ROOT / "eval" / "report.json").read_text(encoding="utf-8"))
    assert report["total"] == 48
    assert report["correct"] == 48
    assert report["false_publishes"] == 0
    assert report["false_holds"] == 0
    assert report["gates_pass"] == 48
    assert report["gates_total"] == 48
    assert report["spend_usd"] == 0.0
    assert report["by_category"]["clean"] == {"correct": 12, "total": 12}
    assert report["by_category"]["pause"] == {"correct": 4, "total": 4}


def test_eval_report_matches_golden_hash():
    report = json.loads((ROOT / "eval" / "report.json").read_text(encoding="utf-8"))
    recorded = (ROOT / "eval" / "golden.sha256").read_text(encoding="utf-8").strip()
    assert report["golden_sha256"] == recorded
