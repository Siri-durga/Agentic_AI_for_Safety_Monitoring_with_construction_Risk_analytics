import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.seed import seed_database

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    seed_database()

client = TestClient(app)

def test_health_check_public():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["ppe_model"] in ["loaded", "missing"]
    assert data["fallback_model"] in ["loaded", "unavailable"]
    assert "llm_provider" in data
    assert data["osha_data"] in ["full", "sample"]

def test_login_demo_user():
    response = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["user"]["email"] == "demo@buildsure.ai"
    assert data["access_token"] is not None

def test_get_projects_authenticated():
    # Login first
    login_res = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/projects", headers=headers)
    assert response.status_code == 200
    projects = response.json()
    assert len(projects) >= 3
    for p in projects:
        assert "risk_score" in p
        assert "band" in p
        assert "open_hazards" in p

def test_dashboard_summary():
    login_res = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["active_projects"] >= 3
    assert data["compliance_rate"] is None or (0.0 <= data["compliance_rate"] <= 100.0)
    assert 0 <= data["portfolio_score"] <= 100
    assert data["band"] in ["Low", "Moderate", "Elevated", "Critical"]
    assert len(data["severity_distribution"]) == 5
    assert len(data["hazards_by_category"]) == 8
    assert len(data["risk_trend"]) == 7

def test_site_risk_agent_run():
    login_res = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Run agent on project 1
    response = client.post("/api/agent/run/1", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "agent_run" in data
    assert data["agent_run"]["status"] == "completed"
    assert len(data["steps"]) == 6
    step_names = [s["node"] for s in data["steps"]]
    assert step_names == [
        "load_data", "detect_hazards", "score_risk",
        "recommend", "decide_and_act", "persist_run"
    ]

def test_vision_model_info():
    response = client.get("/api/vision/model-info")
    assert response.status_code == 200
    data = response.json()
    assert "model_name" in data
    assert data["model_type"] in ["ppe_custom", "coco_fallback"]
    assert "classes" in data
    assert isinstance(data["classes"], list)

def test_vision_history():
    # Unauthenticated request must be rejected
    unauth = client.get("/api/vision/history")
    assert unauth.status_code == 401

    login_res = client.post("/api/auth/login", json={
        "email": "demo@buildsure.ai",
        "password": "Demo@12345"
    })
    token = login_res.json()["access_token"]
    response = client.get("/api/vision/history", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)

