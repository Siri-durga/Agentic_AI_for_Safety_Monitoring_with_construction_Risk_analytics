from collections import Counter, defaultdict
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import Project, SafetyEvent, VisionAnalysis
from app.agents.base import save_agent_finding, get_latest_vision_analysis


def run_worker_safety_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    SPECIALIZED AGENT: WORKER SAFETY AGENT
    Tracks worker safety history and repeat violations using anonymous worker identifiers
    (e.g., W-CAM-001, W-104). Never attempts to identify real people from images.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    session_id = analysis.analysis_session_id if analysis else None

    events_q = db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.source != "sample_simulation"
    )
    if analysis:
        events_q = events_q.filter(SafetyEvent.vision_analysis_id == analysis.id)
    events = events_q.order_by(SafetyEvent.timestamp.desc()).all()

    historical_events = db.query(SafetyEvent).filter(
        SafetyEvent.project_id == project_id,
        SafetyEvent.source != "sample_simulation"
    ).all()
    hist_repeat_workers = sum(1 for e in historical_events if (e.repeat_count or 1) > 1)

    worker_map = defaultdict(list)
    for ev in events:
        worker_map[ev.worker_id].append(ev)

    worker_profiles = []
    repeat_workers = []

    for w_id, evs in worker_map.items():
        total_repeats = sum((e.repeat_count or 1) for e in evs)
        high_risk_cnt = sum(1 for e in evs if e.risk_level == "High")
        cats = Counter(e.violation_category for e in evs)
        top_cat = cats.most_common(1)[0][0] if cats else "None"
        zones = list({e.zone for e in evs})
        is_repeat = len(evs) > 1 or total_repeats > 1

        # Targeted safety training recommendation based on actual violation categories
        training_recs = []
        cat_keys = " ".join(cats.keys()).lower()
        if "helmet" in cat_keys or "ppe" in cat_keys or "vest" in cat_keys:
            training_recs.append("Mandatory PPE Compliance & Daily Pre-Shift Gear Inspection Briefing")
        if "fall" in cat_keys or "height" in cat_keys:
            training_recs.append("Working at Height, Harness Tie-Off & Scaffold Safety Refresher")
        if "vehicle" in cat_keys or "proximity" in cat_keys:
            training_recs.append("Heavy Equipment Blind-Spot & Pedestrian Traffic Awareness")
        if not training_recs:
            training_recs.append("General Site Hazard Recognition & Toolbox Talk")

        profile = {
            "worker_id": w_id,
            "event_count": len(evs),
            "cumulative_detections": total_repeats,
            "high_risk_count": high_risk_cnt,
            "top_violation": top_cat,
            "zones": zones,
            "is_repeat": is_repeat,
            "recommended_training": training_recs,
            "last_seen": evs[0].timestamp.isoformat() if evs else None,
        }
        worker_profiles.append(profile)
        if is_repeat:
            repeat_workers.append(profile)

    # Sort by cumulative detections descending
    worker_profiles.sort(key=lambda x: x["cumulative_detections"], reverse=True)

    # Also evaluate anonymous workers detected in the current image
    current_image_workers = []
    if analysis and analysis.summary:
        persons = analysis.summary.get("persons") or []
        for p in persons:
            w_ref = f"W-CAM-{p.get('id', 1):03d}"
            current_image_workers.append({
                "worker_ref": w_ref,
                "helmet": p.get("helmet", "unknown"),
                "vest": p.get("vest", "unknown"),
                "gloves": p.get("gloves", "unknown"),
                "compliant": p.get("compliant", True),
                "violations": p.get("violations", []),
                "bbox": p.get("bbox"),
            })

    # Record findings
    for rw in repeat_workers[:5]:
        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="worker_safety",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            finding_type="repeat_worker_infraction",
            title=f"Repeat Violation Pattern: {rw['worker_id']}",
            severity="High" if rw["high_risk_count"] > 0 else "Medium",
            confidence=0.95,
            summary=(
                f"Anonymous identifier {rw['worker_id']} has {rw['cumulative_detections']} cumulative detections "
                f"across {rw['event_count']} event(s); top issue: {rw['top_violation']}. "
                f"Recommended training: {', '.join(rw['recommended_training'])}."
            ),
            details=rw
        )

    if not repeat_workers and current_image_workers:
        non_comp = [w for w in current_image_workers if not w["compliant"]]
        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="worker_safety",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            finding_type="worker_ppe_observation",
            title=f"Current Image Worker Check ({len(current_image_workers)} workers)",
            severity="High" if non_comp else "Low",
            confidence=0.90,
            summary=f"Evaluated {len(current_image_workers)} anonymous worker detections in current image; {len(non_comp)} non-compliant.",
            details={"workers": current_image_workers}
        )

    db.commit()

    summary = (
        f"Tracked {len(worker_profiles)} unique anonymous worker identifier(s) "
        + (f"in image #{analysis.id} ({analysis.image_uid})" if analysis else f"on '{project.name}'")
        + f" ({len(repeat_workers)} repeat infraction(s) in scope; {len(current_image_workers)} detected worker(s); "
        f"project historical repeat infractions: {hist_repeat_workers})."
    )

    return {
        "summary": summary,
        "vision_analysis_id": analysis.id if analysis else None,
        "analysis_session_id": session_id,
        "privacy_notice": "Workers are tracked strictly by anonymous session/camera identifiers; facial recognition or real-person guessing is never used.",
        "total_workers_tracked": len(worker_profiles),
        "repeat_violators_count": len(repeat_workers),
        "historical_repeat_violators_count": hist_repeat_workers,
        "current_image_workers": current_image_workers,
        "worker_profiles": worker_profiles[:20],
        "hazards_found": len(repeat_workers) or sum(1 for w in current_image_workers if not w["compliant"]),
        "findings_count": len(worker_profiles) or (1 if current_image_workers else 0),
    }
