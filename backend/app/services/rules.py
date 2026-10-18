from typing import List, Dict, Any, Set
from app.models import SiteObservation
from app.services.scoring import calculate_hazard_score

def evaluate_observation_rules(
    observation: SiteObservation,
    existing_open_hazard_titles: Set[str]
) -> List[Dict[str, Any]]:
    """
    Evaluates rule-based hazard detection conditions against a SiteObservation.
    Avoids creating duplicates if an identical-title Open hazard already exists for the project.
    """
    candidates: List[Dict[str, Any]] = []

    # Rule 1: High wind
    if observation.wind_speed_kmh is not None and observation.wind_speed_kmh >= 40:
        title = "High wind affecting work at height"
        if title not in existing_open_hazard_titles:
            sev, lik = 4, 4
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Working at Height",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": f"Wind speed recorded at {observation.wind_speed_kmh} km/h exceeding safe threshold of 40 km/h.",
                "status": "Open",
                "recommendation": "Suspend all elevated crane operations and exterior scaffold works until wind gusts subside below 40 km/h."
            })

    # Rule 2: Rain
    if observation.weather == "Rain":
        title = "Slippery surfaces / excavation instability"
        if title not in existing_open_hazard_titles:
            sev, lik = 3, 4
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Excavation",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": "Active rainfall creates slippery walkway conditions and trench wall erosion risks.",
                "status": "Open",
                "recommendation": "Inspect trench shoring and erect barrier netting around excavation perimeters."
            })

    # Rule 3: Extreme Heat
    if observation.temperature_c is not None and observation.temperature_c >= 38:
        title = "Heat stress risk"
        if title not in existing_open_hazard_titles:
            sev, lik = 3, 3
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Environmental",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": f"Ambient temperature measured at {observation.temperature_c}°C poses severe heat exhaustion risk.",
                "status": "Open",
                "recommendation": "Enforce mandatory hydration breaks every 45 minutes and provide shaded rest areas."
            })

    # Rule 4: Overdue equipment inspections
    if observation.equipment_inspection_overdue_count is not None and observation.equipment_inspection_overdue_count > 0:
        title = "Overdue equipment inspection"
        if title not in existing_open_hazard_titles:
            count = observation.equipment_inspection_overdue_count
            sev = min(5, 2 + count)
            lik = 4
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Equipment",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": f"{count} heavy machinery/equipment item(s) are overdue for scheduled safety inspections.",
                "status": "Open",
                "recommendation": "Tag out uncertified machinery immediately until certified mechanical inspection is logged."
            })

    # Rule 5: Scaffold inspection status
    if observation.scaffold_inspection_status in ["overdue", "failed"]:
        title = "Scaffold inspection not valid"
        if title not in existing_open_hazard_titles:
            sev = 5 if observation.scaffold_inspection_status == "failed" else 4
            lik = 3
            status_desc = "failed safety checks" if observation.scaffold_inspection_status == "failed" else "overdue for weekly re-tagging"
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Working at Height",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": f"Site scaffolding has {status_desc}.",
                "status": "Open",
                "recommendation": "Red-tag scaffold access ladders and prohibit worker access until re-inspected by competent scaffolding supervisor."
            })

    # Rule 6: Overcrowding / congestion
    if observation.workers_on_site is not None and observation.workers_on_site > 80:
        title = "Overcrowding / congestion"
        if title not in existing_open_hazard_titles:
            sev, lik = 3, 3
            candidates.append({
                "project_id": observation.project_id,
                "title": title,
                "category": "Housekeeping",
                "severity": sev,
                "likelihood": lik,
                "hazard_score": calculate_hazard_score(sev, lik),
                "source": "rule_engine",
                "description": f"Site worker headcount of {observation.workers_on_site} exceeds standard operational zone capacity.",
                "status": "Open",
                "recommendation": "Stagger trade subcontractor shifts and clear arterial walkways of surplus staging materials."
            })

    return candidates
