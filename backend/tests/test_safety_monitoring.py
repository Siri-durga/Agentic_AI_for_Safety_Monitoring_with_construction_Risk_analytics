import uuid
import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.seed import seed_database
from app.database import SessionLocal
from app.models import SafetyEvent, Alert, Project

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    seed_database()

client = TestClient(app)

def get_auth_headers():
    login_res = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

# Test 1: PPE violation is detected and stored
def test_1_ppe_violation_detected_and_stored():
    headers = get_auth_headers()
    w_id = f"W-T1-{uuid.uuid4().hex[:6]}"
    payload = {
        "project_id": 1,
        "worker_id": w_id,
        "zone": "Zone B - Scaffold Level 4",
        "violation_category": "Missing safety helmet",
        "risk_level": "High",
        "evidence_ref": "camera://cam-04/frame_9999.jpg",
        "source": "camera_vision"
    }
    response = client.post("/api/safety-events", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert "event" in data
    assert data["event"]["worker_id"] == w_id
    assert data["event"]["zone"] == "Zone B - Scaffold Level 4"
    assert data["event"]["violation_category"] == "Missing safety helmet"
    assert data["event"]["risk_level"] == "High"
    assert data["event"]["event_status"] in ["alert_generated", "evaluated"]

# Test 2: High-risk violation generates an immediate alert
def test_2_high_risk_violation_generates_alert():
    headers = get_auth_headers()
    w_id = f"W-T2-{uuid.uuid4().hex[:6]}"
    payload = {
        "project_id": 1,
        "worker_id": w_id,
        "zone": "Zone E - Rooftop Operations",
        "violation_category": "Working without fall protection",
        "risk_level": "High"
    }
    response = client.post("/api/safety-events", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["event"]["alert_required"] is True
    assert "Immediate alert generated" in data["event"]["decision_reason"]
    assert data["alert"] is not None
    assert data["alert"]["risk_level"] == "High"
    assert data["alert"]["status"] == "Open"
    assert data["alert"]["repeat_count"] == 1

# Test 3: Medium-risk violation follows configured decision rules
def test_3_medium_risk_decision_rules():
    headers = get_auth_headers()
    w_id_a = f"W-T3A-{uuid.uuid4().hex[:6]}"
    # 3a: Isolated medium risk in standard zone without prior infractions -> No alert
    payload_no_alert = {
        "project_id": 1,
        "worker_id": w_id_a,
        "zone": "Zone D - Material Staging Yard",
        "violation_category": "Missing safety vest",
        "risk_level": "Medium"
    }
    res1 = client.post("/api/safety-events", json=payload_no_alert, headers=headers)
    assert res1.status_code == 201
    data1 = res1.json()
    assert data1["event"]["alert_required"] is False
    assert "No alert generated" in data1["event"]["decision_reason"]
    assert data1["alert"] is None

    # 3b: Medium risk in high-hazard zone (e.g. Scaffolding or Trench) -> Alert generated
    w_id_b = f"W-T3B-{uuid.uuid4().hex[:6]}"
    payload_alert = {
        "project_id": 1,
        "worker_id": w_id_b,
        "zone": "Zone B - Scaffold Level 4",
        "violation_category": "Missing safety vest",
        "risk_level": "Medium"
    }
    res2 = client.post("/api/safety-events", json=payload_alert, headers=headers)
    assert res2.status_code == 201
    data2 = res2.json()
    assert data2["event"]["alert_required"] is True
    assert "Alert generated" in data2["event"]["decision_reason"]
    assert data2["alert"] is not None

# Test 4: Low-risk violation recorded without an unnecessary alert
def test_4_low_risk_violation_no_alert():
    headers = get_auth_headers()
    w_id = f"W-T4-{uuid.uuid4().hex[:6]}"
    payload = {
        "project_id": 1,
        "worker_id": w_id,
        "zone": "Zone D - Material Staging Yard",
        "violation_category": "Improper tool handling",
        "risk_level": "Low"
    }
    response = client.post("/api/safety-events", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["event"]["alert_required"] is False
    assert data["event"]["event_status"] == "no_alert"
    assert "No alert required" in data["event"]["decision_reason"]
    assert data["alert"] is None

# Test 5 & 6: Repeated detection does not create duplicate alert or duplicate notifications
def test_5_and_6_repeated_detection_deduplication():
    headers = get_auth_headers()
    worker_id = f"W-T5-{uuid.uuid4().hex[:6]}"
    zone = "Zone B - Scaffold Level 4"
    category = "Missing safety helmet"
    payload = {
        "project_id": 1,
        "worker_id": worker_id,
        "zone": zone,
        "violation_category": category,
        "risk_level": "High"
    }
    res1 = client.post("/api/safety-events", json=payload, headers=headers)
    assert res1.status_code == 201
    data1 = res1.json()
    alert1 = data1["alert"]
    assert alert1 is not None
    alert_id = alert1["id"]
    assert alert1["repeat_count"] == 1
    assert data1["is_new_alert"] is True

    # Repeated detection for same worker and incident
    res2 = client.post("/api/safety-events", json=payload, headers=headers)
    assert res2.status_code == 201
    data2 = res2.json()
    alert2 = data2["alert"]
    assert alert2 is not None
    # Must update the existing alert ID, not create a new one!
    assert alert2["id"] == alert_id
    assert alert2["repeat_count"] == 2
    assert data2["is_new_alert"] is False
    assert "Repeated violation" in alert2["message"]

    # Verify directly from alerts list that only one alert exists for this worker
    list_res = client.get(f"/api/alerts?worker_id={worker_id}", headers=headers)
    assert list_res.status_code == 200
    alerts_for_worker = list_res.json()
    assert len(alerts_for_worker) == 1
    assert alerts_for_worker[0]["repeat_count"] == 2

# Test 7 & 8: Safety officer can acknowledge and resolve alerts; resolved alerts appear in history
def test_7_and_8_acknowledge_and_resolve_alert():
    headers = get_auth_headers()
    w_id = f"W-T7-{uuid.uuid4().hex[:6]}"
    # Create incident that triggers an alert
    res = client.post("/api/safety-events", json={
        "project_id": 1,
        "worker_id": w_id,
        "zone": "Zone C - Trench Excavation",
        "violation_category": "Missing safety helmet",
        "risk_level": "High"
    }, headers=headers)
    alert_id = res.json()["alert"]["id"]

    # 1. Acknowledge alert
    ack_res = client.patch(f"/api/alerts/{alert_id}/acknowledge", json={
        "officer_name": "Safety Officer Sarah Jenkins"
    }, headers=headers)
    assert ack_res.status_code == 200
    ack_data = ack_res.json()
    assert ack_data["status"] == "Acknowledged"
    assert ack_data["acknowledged_by"] == "Safety Officer Sarah Jenkins"
    assert ack_data["acknowledged_at"] is not None

    # 2. Resolve alert
    resolve_res = client.patch(f"/api/alerts/{alert_id}/resolve", json={
        "resolution_notes": "Toolbox briefing conducted; worker provided standard hardhat.",
        "officer_name": "Safety Officer Sarah Jenkins"
    }, headers=headers)
    assert resolve_res.status_code == 200
    res_data = resolve_res.json()
    assert res_data["status"] == "Resolved"
    assert res_data["resolution_notes"] == "Toolbox briefing conducted; worker provided standard hardhat."
    assert res_data["resolved_at"] is not None

    # 3. Check alert history contains the resolved alert
    history_res = client.get("/api/alerts/history", headers=headers)
    assert history_res.status_code == 200
    history = history_res.json()
    matching = [a for a in history if a["id"] == alert_id]
    assert len(matching) == 1
    assert matching[0]["status"] == "Resolved"

# Test 9: Correct construction zone identified as having highest number of violations
def test_9_highest_violation_zone_identified():
    headers = get_auth_headers()
    analytics_res = client.get("/api/safety-analytics", headers=headers)
    assert analytics_res.status_code == 200
    data = analytics_res.json()
    assert "zone_analysis" in data
    # In seeded data, Zone B - Scaffold Level 4 has the most violations
    assert data["zone_analysis"]["highest_violation_zone"] == "Zone B - Scaffold Level 4"
    assert data["zone_analysis"]["highest_zone_count"] >= 5

# Test 10: All KPI values match stored database records
def test_10_kpis_match_database_records():
    headers = get_auth_headers()
    analytics_res = client.get("/api/safety-analytics", headers=headers)
    assert analytics_res.status_code == 200
    kpis = analytics_res.json()["kpis"]

    db = SessionLocal()
    try:
        actual_total_events = db.query(SafetyEvent).count()
        actual_unique_workers = len({e.worker_id for e in db.query(SafetyEvent.worker_id).all()})
        actual_high_risk = db.query(SafetyEvent).filter(SafetyEvent.risk_level == "High").count()
        actual_open_alerts = db.query(Alert).filter(Alert.status == "Open").count()
        actual_resolved_alerts = db.query(Alert).filter(Alert.status == "Resolved").count()

        assert kpis["total_violations"] == actual_total_events
        assert kpis["unique_workers"] == actual_unique_workers
        assert kpis["high_risk_count"] == actual_high_risk
        assert kpis["open_alerts"] == actual_open_alerts
        assert kpis["resolved_alerts"] == actual_resolved_alerts
    finally:
        db.close()

# Test 11: Filters update the analytics correctly
def test_11_filters_update_analytics():
    headers = get_auth_headers()
    # Filter by specific zone
    zone_target = "Zone B - Scaffold Level 4"
    res_zone = client.get(f"/api/safety-analytics?zone={zone_target}", headers=headers)
    assert res_zone.status_code == 200
    zone_data = res_zone.json()

    db = SessionLocal()
    try:
        expected_zone_violations = db.query(SafetyEvent).filter(SafetyEvent.zone == zone_target).count()
        assert zone_data["kpis"]["total_violations"] == expected_zone_violations
    finally:
        db.close()

    # Filter by risk level
    res_risk = client.get("/api/safety-analytics?risk_level=High", headers=headers)
    assert res_risk.status_code == 200
    risk_data = res_risk.json()
    assert risk_data["kpis"]["medium_risk_count"] == 0
    assert risk_data["kpis"]["low_risk_count"] == 0
    assert risk_data["kpis"]["total_violations"] == risk_data["kpis"]["high_risk_count"]

# Test 12: No-alert category displays correct decision reasons
def test_12_no_alert_category_displays_reasons():
    headers = get_auth_headers()
    res = client.get("/api/safety-analytics/no-alerts", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "no_alert_events" in data
    assert len(data["no_alert_events"]) >= 2
    for item in data["no_alert_events"]:
        assert "event_id" in item
        assert "worker_id" in item
        assert "zone" in item
        assert "violation_category" in item
        assert "risk_level" in item
        assert "decision_reason" in item
        assert len(item["decision_reason"]) > 10

# Test 13: Error handling & validation
def test_13_error_handling_and_validation():
    headers = get_auth_headers()
    # Invalid project ID
    res = client.post("/api/safety-events", json={
        "project_id": 999999,
        "worker_id": "W-999",
        "zone": "Nonexistent",
        "violation_category": "Missing safety helmet"
    }, headers=headers)
    assert res.status_code == 404
    assert "Project with ID 999999 not found" in res.json()["detail"]

    # Missing mandatory field
    res_bad = client.post("/api/safety-events", json={
        "project_id": 1,
        "worker_id": ""  # worker_id must have min_length 1
    }, headers=headers)
    assert res_bad.status_code == 422
