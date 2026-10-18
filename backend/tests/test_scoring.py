import pytest
from app.models import Hazard
from app.services.scoring import (
    calculate_hazard_score,
    get_risk_band,
    calculate_project_risk_score,
    calculate_portfolio_risk_score,
)

def test_calculate_hazard_score():
    assert calculate_hazard_score(1, 1) == 1
    assert calculate_hazard_score(5, 5) == 25
    assert calculate_hazard_score(4, 3) == 12
    # Clamping
    assert calculate_hazard_score(0, 10) == 5

def test_get_risk_band():
    assert get_risk_band(0) == "Low"
    assert get_risk_band(24) == "Low"
    assert get_risk_band(25) == "Moderate"
    assert get_risk_band(49) == "Moderate"
    assert get_risk_band(50) == "Elevated"
    assert get_risk_band(74) == "Elevated"
    assert get_risk_band(75) == "Critical"
    assert get_risk_band(100) == "Critical"

def test_calculate_project_risk_score_empty():
    res = calculate_project_risk_score([])
    assert res["score"] == 0
    assert res["band"] == "Low"
    assert res["open_hazards"] == 0
    assert res["top_category"] is None

def test_calculate_project_risk_score_all_resolved():
    h = Hazard(
        id=1, project_id=1, title="Old issue", category="PPE",
        severity=4, likelihood=4, hazard_score=16, status="Resolved"
    )
    res = calculate_project_risk_score([h])
    assert res["score"] == 0
    assert res["band"] == "Low"
    assert res["open_hazards"] == 0

def test_calculate_project_risk_score_active():
    h = Hazard(
        id=1, project_id=1, title="Fall hazard", category="Working at Height",
        severity=4, likelihood=4, hazard_score=16, status="Open"
    )
    res = calculate_project_risk_score([h])
    # 16 / 25 * 60 + 4 = 38.4 + 4 = 42.4 -> 42
    assert res["score"] == 42
    assert res["band"] == "Moderate"
    assert res["open_hazards"] == 1
    assert res["top_category"] == "Working at Height"

def test_calculate_portfolio_risk_score():
    assert calculate_portfolio_risk_score([])["score"] == 0
    res = calculate_portfolio_risk_score([40, 60, 80])
    assert res["score"] == 60
    assert res["band"] == "Elevated"
