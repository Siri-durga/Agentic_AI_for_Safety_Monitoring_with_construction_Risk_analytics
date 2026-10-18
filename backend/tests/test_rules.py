import pytest
from app.models import SiteObservation
from app.services.rules import evaluate_observation_rules

def test_evaluate_observation_rules_all_triggered():
    obs = SiteObservation(
        project_id=1,
        weather="Rain",
        wind_speed_kmh=45.0,
        temperature_c=39.0,
        workers_on_site=90,
        equipment_inspection_overdue_count=2,
        scaffold_inspection_status="failed",
    )
    existing_titles = set()
    hazards = evaluate_observation_rules(obs, existing_titles)

    titles = [h["title"] for h in hazards]
    assert "High wind affecting work at height" in titles
    assert "Slippery surfaces / excavation instability" in titles
    assert "Heat stress risk" in titles
    assert "Overdue equipment inspection" in titles
    assert "Scaffold inspection not valid" in titles
    assert "Overcrowding / congestion" in titles
    assert len(hazards) == 6

def test_evaluate_observation_rules_deduplication():
    obs = SiteObservation(
        project_id=1,
        weather="Rain",
        wind_speed_kmh=45.0,
        temperature_c=25.0,
        workers_on_site=30,
        equipment_inspection_overdue_count=0,
        scaffold_inspection_status="ok",
    )
    # If High wind hazard is already open, do not re-create it
    existing_titles = {"High wind affecting work at height"}
    hazards = evaluate_observation_rules(obs, existing_titles)

    titles = [h["title"] for h in hazards]
    assert "High wind affecting work at height" not in titles
    assert "Slippery surfaces / excavation instability" in titles
    assert len(hazards) == 1
