"""Monitoring tests: simulated production metrics and drift flags."""

from __future__ import annotations

from fastapi.testclient import TestClient

from enterprise_data.api import app

client = TestClient(app)


def test_drift_flag_below_threshold():
    rows = {row["asset_id"]: row for row in client.get("/api/monitoring").json()}
    fin05 = rows["T-FIN-05"]
    assert fin05["accuracy_pct"] == 94
    assert fin05["accuracy_threshold"] == 97
    assert fin05["drift"] is True


def test_no_drift_above_threshold():
    rows = {row["asset_id"]: row for row in client.get("/api/monitoring").json()}
    hr01 = rows["T-HR-01"]
    assert hr01["accuracy_pct"] == 97
    assert hr01["accuracy_threshold"] == 95
    assert hr01["drift"] is False


def test_cost_per_day_derivation():
    rows = {row["asset_id"]: row for row in client.get("/api/monitoring").json()}
    hr01 = rows["T-HR-01"]
    assert hr01["cost_per_query_usd"] == 0.02
    assert hr01["daily_queries"] == 420
    assert hr01["cost_per_day_usd"] == 8.40
