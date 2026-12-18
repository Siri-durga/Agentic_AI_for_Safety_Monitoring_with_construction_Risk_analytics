from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import (
    Project, Hazard, Incident, SafetyEvent, ComplianceAssessment, InsuranceAssessment
)
from app.agents.base import save_agent_finding, get_latest_vision_analysis
from app.services.scoring import calculate_project_risk_score


def run_insurance_risk_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    AGENT 4: INSURANCE RISK AGENT
    Evaluates insurance-related loss exposure indicators using verified site evidence,
    Risk Assessment scores, Compliance findings, and historical incident records.
    Strictly avoids fabricating premiums, policy coverage, claim amounts, or financial payouts.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    session_id = analysis.analysis_session_id if analysis else None

    # Clear prior insurance assessments for this vision_analysis_id on retry
    if analysis:
        db.query(InsuranceAssessment).filter(
            InsuranceAssessment.vision_analysis_id == analysis.id
        ).delete()
        db.flush()

        hazards = db.query(Hazard).filter(
            Hazard.project_id == project_id,
            Hazard.vision_analysis_id == analysis.id,
            Hazard.status != "Resolved"
        ).all()
        events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.vision_analysis_id == analysis.id,
            SafetyEvent.source != "sample_simulation"
        ).all()
        compliance_rows = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.project_id == project_id,
            ComplianceAssessment.vision_analysis_id == analysis.id
        ).order_by(ComplianceAssessment.created_at.desc()).all()
    else:
        hazards = db.query(Hazard).filter(Hazard.project_id == project_id, Hazard.status != "Resolved").all()
        events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.source != "sample_simulation"
        ).all()
        compliance_rows = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.project_id == project_id
        ).order_by(ComplianceAssessment.created_at.desc()).limit(10).all()

    incidents = db.query(Incident).filter(Incident.project_id == project_id).all()
    risk_info = calculate_project_risk_score(hazards)
    project_score = risk_info["score"]

    high_incidents = [i for i in incidents if i.severity == "High"] if analysis is None else []
    repeat_events = [e for e in events if (e.repeat_count or 1) > 1]
    non_compliant = [c for c in compliance_rows if c.status in ("Non-Compliant", "Potential Violation")]

    # Map real hazards/events into Insurance Exposure Categories
    exposure_buckets = {
        "Workplace Injury": {"indicators": [], "preventive": []},
        "Equipment Damage": {"indicators": [], "preventive": []},
        "Property Damage": {"indicators": [], "preventive": []},
        "Operational Interruption": {"indicators": [], "preventive": []},
    }

    for h in hazards:
        cat = h.category
        if cat in ("PPE", "Working at Height", "Environmental", "Housekeeping"):
            exposure_buckets["Workplace Injury"]["indicators"].append(f"{h.title} (Hazard Score {h.hazard_score}/25)")
            if h.recommendation:
                exposure_buckets["Workplace Injury"]["preventive"].append(h.recommendation)
        if cat == "Equipment":
            exposure_buckets["Equipment Damage"]["indicators"].append(f"{h.title} (Hazard Score {h.hazard_score}/25)")
            if h.recommendation:
                exposure_buckets["Equipment Damage"]["preventive"].append(h.recommendation)
        if cat in ("Electrical", "Excavation"):
            exposure_buckets["Property Damage"]["indicators"].append(f"{h.title} (Hazard Score {h.hazard_score}/25)")
            if h.recommendation:
                exposure_buckets["Property Damage"]["preventive"].append(h.recommendation)
        if h.severity >= 4:
            exposure_buckets["Operational Interruption"]["indicators"].append(f"High-severity condition: {h.title} (stop-work exposure)")
            exposure_buckets["Operational Interruption"]["preventive"].append("Resolve high-severity hazards immediately to prevent statutory stop-work orders.")

    for ev in events:
        if ev.event_status != "resolved":
            if "helmet" in ev.violation_category.lower() or "fall" in ev.violation_category.lower() or "ppe" in ev.violation_category.lower() or "vest" in ev.violation_category.lower():
                exposure_buckets["Workplace Injury"]["indicators"].append(
                    f"Event {ev.id}: {ev.violation_category} in {ev.zone} (repeat_count={ev.repeat_count or 1})"
                )
            elif "vehicle" in ev.violation_category.lower() or "proximity" in ev.violation_category.lower():
                exposure_buckets["Equipment Damage"]["indicators"].append(
                    f"Event {ev.id}: {ev.violation_category} in {ev.zone}"
                )

    for nc in non_compliant:
        exposure_buckets["Operational Interruption"]["indicators"].append(
            f"Regulatory non-conformance ({nc.requirement} — {nc.status})"
        )

    # Determine exposure level per category from verified evidence
    linked_event_id = events[0].id if events else None
    policy_msg = "Policy information unavailable (no active insurance policy record configured in platform)"

    assessments_created = []
    highest_level = "Low"
    level_rank = {"Low": 0, "Moderate": 1, "Elevated": 2, "Critical": 3}

    for exp_cat, data in exposure_buckets.items():
        inds = list(dict.fromkeys(data["indicators"]))
        prevs = list(dict.fromkeys(data["preventive"])) or [
            f"Maintain verified inspection trails and resolve open {exp_cat.lower()} indicators."
        ]

        if not inds:
            level = "Low"
            reasoning = f"No active {exp_cat.lower()} exposure indicators detected in current project telemetry or evidence."
        else:
            has_repeat = len(repeat_events) > 0
            if project_score >= 75 or len(inds) >= 4 or (len(high_incidents) >= 1 and has_repeat):
                level = "Critical"
            elif project_score >= 50 or len(inds) >= 2 or has_repeat:
                level = "Elevated"
            else:
                level = "Moderate"
            reasoning = (
                f"Identified {len(inds)} verified {exp_cat.lower()} indicator(s) with project risk score {project_score}/100, "
                f"{len(high_incidents)} high-severity incident(s), and {len(repeat_events)} repeat condition(s)."
            )

        if level_rank[level] > level_rank[highest_level]:
            highest_level = level

        ia = InsuranceAssessment(
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=linked_event_id,
            agent_run_id=agent_run_id,
            exposure_category=exp_cat,
            exposure_level=level,
            risk_indicators=inds,
            repeat_condition_flag=len(repeat_events) > 0,
            policy_status=policy_msg,
            reasoning=reasoning,
            preventive_measures=prevs[:5]
        )
        db.add(ia)
        assessments_created.append({
            "exposure_category": exp_cat,
            "exposure_level": level,
            "risk_indicators": inds,
            "repeat_condition_flag": len(repeat_events) > 0,
            "policy_status": policy_msg,
            "reasoning": reasoning,
            "preventive_measures": prevs[:5]
        })

        if inds:
            save_agent_finding(
                db=db,
                agent_run_id=agent_run_id,
                agent_name="insurance_risk",
                project_id=project_id,
                vision_analysis_id=analysis.id if analysis else None,
                analysis_session_id=session_id,
                safety_event_id=linked_event_id,
                finding_type="insurance_exposure",
                title=f"{exp_cat} Exposure: {level}",
                severity="High" if level in ("Elevated", "Critical") else "Medium",
                confidence=0.90,
                summary=reasoning,
                details={"indicators": inds, "policy_status": policy_msg}
            )

    db.commit()

    summary = (
        f"Insurance Risk Agent assessed 4 exposure categories for '{project.name}'. "
        f"Overall exposure indicator: {highest_level}. {policy_msg}."
    )

    return {
        "summary": summary,
        "overall_exposure_level": highest_level,
        "policy_status": policy_msg,
        "risk_score": project_score,
        "repeat_conditions_detected": len(repeat_events),
        "historical_incidents_evaluated": len(incidents),
        "assessments": assessments_created,
        "hazards_found": sum(len(a["risk_indicators"]) for a in assessments_created),
        "findings_count": len(assessments_created),
    }
