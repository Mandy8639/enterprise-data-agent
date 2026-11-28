"""API tests: FastAPI backend over the agent and the asset fleet."""

from __future__ import annotations

from fastapi.testclient import TestClient

from enterprise_data.api import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "agent": "enterprise-data-agent"}


def test_domains():
    response = client.get("/api/domains")
    assert response.status_code == 200
    domains = response.json()
    assert [d["domain_id"] for d in domains] == ["hr", "finance", "procurement"]
    assert sum(d["asset_count"] for d in domains) == 28


def test_assets():
    response = client.get("/api/assets")
    assert response.status_code == 200
    assets = response.json()
    assert len(assets) == 28
    assert all(a["simulated"] is True for a in assets)


def test_asset_detail():
    response = client.get("/api/assets/T-HR-01")
    assert response.status_code == 200
    asset = response.json()
    assert asset["name"] == "Employees"
    assert asset["exceptions"] == []
    assert "Employee master table" in asset["description"]


def test_asset_404():
    response = client.get("/api/assets/T-XX-99")
    assert response.status_code == 404


def test_monitoring():
    response = client.get("/api/monitoring")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 28
    by_id = {row["asset_id"]: row for row in rows}
    assert by_id["T-FIN-05"]["drift"] is True
    assert by_id["T-HR-01"]["drift"] is False


def test_exceptions():
    response = client.get("/api/exceptions")
    assert response.status_code == 200
    queue = response.json()
    ids = [item["asset_id"] for item in queue]
    assert "T-HR-03" in ids  # alert stage
    assert "T-FIN-05" in ids  # accuracy below the finance threshold
    assert "T-PR-06" in ids  # accuracy below the procurement threshold


def test_cases_seed_golden_ids():
    response = client.get("/api/cases")
    assert response.status_code == 200
    ids = [c["case_id"] for c in response.json()]
    assert all(f"ED-{n:03d}" in ids for n in range(1, 49))


def test_case_detail():
    response = client.get("/api/cases/ED-001")
    assert response.status_code == 200
    case = response.json()
    assert case["decision"] == "PROPOSE"
    assert case["guidance"] is not None
    assert case["guidance"]["answer_id"] == "T-HR-01"
    assert len(case["records"]) == 2


def test_case_404():
    response = client.get("/api/cases/ED-999")
    assert response.status_code == 404


def test_intake_creates_case():
    response = client.post(
        "/api/intake",
        json={
            "request_text": "How many active employees do we have?",
            "requester_id": "REQ-01",
            "domain": "hr",
            "freshness_target_days": 7,
        },
    )
    assert response.status_code == 201
    case = response.json()
    assert case["case_id"].startswith("UI-")
    assert case["decision"] == "PROPOSE"
    assert case["published"] is True
    assert case["applied"] is False


def test_intake_empty_text_422():
    response = client.post(
        "/api/intake",
        json={
            "request_text": "   ",
            "requester_id": "REQ-01",
            "domain": "hr",
            "freshness_target_days": 7,
        },
    )
    assert response.status_code == 422


def test_intake_unknown_requester_422():
    response = client.post(
        "/api/intake",
        json={
            "request_text": "How many active employees do we have?",
            "requester_id": "REQ-99",
            "domain": "hr",
            "freshness_target_days": 7,
        },
    )
    assert response.status_code == 422


def test_publish_propose_case():
    response = client.post("/api/cases/ED-002/publish")
    assert response.status_code == 200
    case = response.json()
    assert case["decision"] == "PROPOSE"
    assert case["applied"] is True
    assert case["sent"] is True


def test_pause_published_case():
    created = client.post(
        "/api/intake",
        json={
            "request_text": "List all vendors by category.",
            "requester_id": "REQ-03",
            "domain": "procurement",
            "freshness_target_days": 7,
        },
    ).json()
    case_id = created["case_id"]
    published = client.post(f"/api/cases/{case_id}/publish")
    assert published.status_code == 200
    paused = client.post(f"/api/cases/{case_id}/pause")
    assert paused.status_code == 200
    assert paused.json()["paused"] is True
    audit = client.get("/api/audit").json()
    assert any(entry["tool"] == "pause" and entry["case_id"] == case_id for entry in audit)
