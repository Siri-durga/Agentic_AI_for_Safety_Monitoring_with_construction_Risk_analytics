from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.models import SafetyEvent, Alert

# High-hazard zone identifiers
HIGH_HAZARD_ZONE_KEYWORDS = [
    "scaffold", "height", "roof", "trench", "excavation", "crane", "heavy machinery", "shaft", "elevator"
]

DEFAULT_RECOMMENDED_ACTIONS = {
    "Missing safety helmet": "Halt work immediately; supply certified Type I/II hardhat before worker re-enters the active work zone.",
    "Missing safety vest": "Direct worker to don high-visibility Class 2/3 safety vest prior to vehicle proximity or transit operations.",
    "Missing required PPE": "Issue required task-specific protective equipment (gloves, eye protection, or respiratory gear).",
    "Unsafe worker behavior": "Intervene immediately; conduct supervisor coaching and ensure fall arrest/safety harness tie-off.",
    "Working without fall protection": "Immediately remove worker from leading edge; inspect and connect 100% tie-off harness lifeline.",
    "Unauthorized zone access": "Escort worker to muster point; verify site credentials and required zone permit clearance.",
    "Improper tool handling": "Inspect tool condition; enforce lanyard tethering and PPE gloves compliance."
}

def is_high_hazard_zone(zone_name: str) -> bool:
    """Checks if zone name contains high-hazard indicators."""
    low = (zone_name or "").lower()
    return any(k in low for k in HIGH_HAZARD_ZONE_KEYWORDS)

def evaluate_safety_event(
    db: Session,
    project_id: int,
    worker_id: str,
    zone: str,
    violation_category: str,
    base_risk_level: str,
    lookback_hours: int = 24
) -> Dict[str, Any]:
    """
    Evaluates a safety violation event using deterministic, configurable safety rules.
    Considers:
    - Base risk level (High, Medium, Low)
    - Construction zone hazard tier
    - Worker's prior violation count in the configured lookback window (default 24h)
    - Distinguishes clearly between High, Medium, and Low risk
    Returns:
    {
        "alert_required": bool,
        "evaluated_risk_level": str,
        "decision_reason": str,
        "recommended_action": str,
        "prior_violation_count": int
    }
    """
    # 1. Look up worker's previous violations in the time window
    cutoff = datetime.utcnow() - timedelta(hours=lookback_hours)
    prior_events = db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.worker_id == worker_id,
        SafetyEvent.timestamp >= cutoff
    ).all()
    prior_count = len(prior_events)

    in_hazardous_zone = is_high_hazard_zone(zone)
    normalized_risk = (base_risk_level or "Medium").capitalize()
    if normalized_risk not in ["High", "Medium", "Low"]:
        normalized_risk = "Medium"

    # Category-based baseline validation (ensure realistic risk grading)
    if "fall protection" in violation_category.lower() or "unsafe worker behavior" in violation_category.lower():
        normalized_risk = "High"
    elif "helmet" in violation_category.lower() and in_hazardous_zone:
        normalized_risk = "High"
    elif "tool" in violation_category.lower() and normalized_risk == "High":
        # Do not classify simple tool infractions as high risk unless repeat
        normalized_risk = "Low" if prior_count == 0 else "Medium"

    # 2. Decision logic per risk tier
    if normalized_risk == "High":
        alert_required = True
        decision_reason = (
            f"Immediate alert generated: High-risk safety violation ({violation_category}) "
            f"detected in {zone}. Mandatory supervisor intervention required."
        )

    elif normalized_risk == "Medium":
        if prior_count >= 1:
            alert_required = True
            decision_reason = (
                f"Alert generated: Medium-risk violation ({violation_category}) escalated due to "
                f"repeated infractions by worker {worker_id} ({prior_count} prior in last {lookback_hours}h)."
            )
        elif in_hazardous_zone:
            alert_required = True
            decision_reason = (
                f"Alert generated: Medium-risk violation ({violation_category}) requires proactive escalation "
                f"due to elevated hazard level in {zone}."
            )
        else:
            alert_required = False
            decision_reason = (
                f"No alert generated: Isolated medium-risk observation ({violation_category}) in standard zone; "
                f"worker {worker_id} has clean recent history. Recorded for supervisor log."
            )

    else:  # Low risk
        if prior_count >= 3:
            alert_required = True
            decision_reason = (
                f"Alert generated: Low-risk violation ({violation_category}) escalated after "
                f"{prior_count} cumulative infractions by worker {worker_id} in {lookback_hours}h."
            )
        else:
            alert_required = False
            decision_reason = (
                f"No alert required: Low-risk single occurrence ({violation_category}) "
                f"recorded for safety analytics and trend monitoring."
            )

    # 3. Determine recommended action
    action = DEFAULT_RECOMMENDED_ACTIONS.get(
        violation_category,
        f"Conduct immediate field review with worker {worker_id} and document corrective safety measure in {zone}."
    )

    return {
        "alert_required": alert_required,
        "evaluated_risk_level": normalized_risk,
        "decision_reason": decision_reason,
        "recommended_action": action,
        "prior_violation_count": prior_count
    }
