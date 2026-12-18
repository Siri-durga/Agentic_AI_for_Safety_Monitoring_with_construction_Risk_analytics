from collections import Counter
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import Project, SafetyEvent, VisionAnalysis, Alert
from app.agents.base import save_agent_finding, get_latest_vision_analysis
from app.services.safety_agent import process_vision_analysis_events


def run_incident_intelligence_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    SPECIALIZED AGENT: INCIDENT INTELLIGENCE AGENT
    Consolidates CV detections into unique deduplicated SafetyEvents, manages lifecycle,
    detects recurring violation patterns across zones/categories, and connects historical events.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    session_id = analysis.analysis_session_id if analysis else None
    processed_events: List[SafetyEvent] = []
    processed_alerts: List[Alert] = []

    if analysis:
        res = process_vision_analysis_events(
            db=db,
            analysis_id=analysis.id,
            project_id=project_id,
            zone=analysis.zone
        )
        processed_events = res.get("safety_events", [])
        processed_alerts = res.get("alerts", [])

    # Scoped events vs separated historical project lifecycle totals
    scoped_events = processed_events if analysis else db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.source != "sample_simulation"
    ).order_by(SafetyEvent.timestamp.desc()).all()

    all_events = db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.source != "sample_simulation"
    ).order_by(SafetyEvent.timestamp.desc()).all()

    open_events = [e for e in scoped_events if e.event_status != "resolved"]
    resolved_events = [e for e in scoped_events if e.event_status == "resolved"]

    cat_counts = Counter(e.violation_category for e in scoped_events)
    zone_counts = Counter(e.zone for e in scoped_events)
    recurring_patterns = [
        {"category": cat, "occurrences": cnt, "total_detections": sum((e.repeat_count or 1) for e in scoped_events if e.violation_category == cat)}
        for cat, cnt in cat_counts.most_common()
        if cnt > 1 or sum((e.repeat_count or 1) for e in scoped_events if e.violation_category == cat) > 1
    ]

    for ev in processed_events:
        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="incident_intelligence",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=ev.id,
            finding_type="event_consolidation",
            title=f"Consolidated Event {ev.id}: {ev.violation_category}",
            severity=ev.risk_level,
            confidence=ev.confidence,
            bbox=ev.bounding_box,
            summary=(
                f"Event {ev.id} ({ev.event_status}, repeat_count={ev.repeat_count or 1}) in {ev.zone}. "
                f"{ev.decision_reason or ''}"
            ),
            details={"event_id": ev.id, "alert_id": ev.alert_id, "fingerprint": ev.event_fingerprint}
        )

    db.commit()

    summary = (
        f"Consolidated {len(processed_events)} event(s) from current evidence ({len(processed_alerts)} linked alert(s)). "
        f"Scoped totals: {len(open_events)} active, {len(resolved_events)} resolved "
        f"(Historical project total: {len(all_events)} event(s))."
    )

    return {
        "summary": summary,
        "vision_analysis_id": analysis.id if analysis else None,
        "analysis_session_id": session_id,
        "processed_event_ids": [e.id for e in processed_events],
        "linked_alert_ids": [a.id for a in processed_alerts],
        "total_events": len(scoped_events),
        "historical_project_total_events": len(all_events),
        "open_events_count": len(open_events),
        "resolved_events_count": len(resolved_events),
        "recurring_patterns": recurring_patterns,
        "top_zones": [{"zone": z, "count": c} for z, c in zone_counts.most_common(5)],
        "hazards_found": len(open_events),
        "findings_count": len(processed_events) + len(recurring_patterns),
    }
