from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import (
    Project, ComplianceAssessment, SafetyEvent, SiteObservation, VisionAnalysis
)
from app.agents.base import save_agent_finding, get_latest_vision_analysis
from app.services.vision import PERSON_KEYWORDS, VEHICLE_KEYWORDS, boxes_are_near_or_overlapping


def run_safety_compliance_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    AGENT 3: SAFETY COMPLIANCE AGENT
    Evaluates visible safety conditions and site telemetry against configured safety requirements.
    - Distinguishes Compliant, Potential Violation, Non-Compliant, and Unable to Verify.
    - Computes compliance score strictly over assessable requirements (excludes Unable to Verify).
    - Clearly labels US OSHA reference standards vs India BOCW/IS advisory equivalents.
    - Never claims an entire construction site is legally compliant/non-compliant from one image.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    latest_obs = db.query(SiteObservation).filter(
        SiteObservation.project_id == project_id
    ).order_by(SiteObservation.observed_at.desc()).first()

    # Clear prior compliance assessments for this specific vision_analysis_id on retry to avoid duplicates
    if analysis:
        db.query(ComplianceAssessment).filter(
            ComplianceAssessment.vision_analysis_id == analysis.id
        ).delete()
        db.flush()

    detections = (analysis.detections or []) if analysis else []
    summary_data = (analysis.summary or {}) if analysis else {}
    persons = summary_data.get("persons") or []
    active_zone = (analysis.zone if analysis and analysis.zone else None) or "General Site Area"

    # Linked safety events for this analysis
    linked_events = []
    if analysis:
        linked_events = db.query(SafetyEvent).filter(
            SafetyEvent.vision_analysis_id == analysis.id
        ).all()

    def _find_event_id(keyword: str) -> Optional[str]:
        for ev in linked_events:
            if keyword in ev.violation_category.lower():
                return ev.id
        return linked_events[0].id if linked_events else None

    assessments_data: List[Dict[str, Any]] = []

    # Requirement 1: Head Protection (Hardhats / Helmets)
    helmet_worn = [d for d in detections if d.get("kind") == "ppe_worn" and any(k in d.get("class_name", "").lower() for k in ["hardhat", "helmet"])]
    helmet_missing = [d for d in detections if d.get("kind") == "ppe_missing" and any(k in d.get("class_name", "").lower() for k in ["hardhat", "helmet"])]
    if persons:
        missing_p_helmets = [p for p in persons if p.get("helmet") == "missing"]
        worn_p_helmets = [p for p in persons if p.get("helmet") == "worn"]
    else:
        missing_p_helmets = helmet_missing
        worn_p_helmets = helmet_worn

    if missing_p_helmets:
        max_conf = max([float(d.get("confidence", 0.0)) for d in helmet_missing], default=0.75)
        status = "Non-Compliant" if max_conf >= 0.5 else "Potential Violation"
        assessments_data.append({
            "requirement": "Head Protection (Safety Hardhats / Helmets)",
            "standard_code": "US OSHA 29 CFR 1926.100 | India BOCW Rule 46 / IS 2925:1984 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"{len(missing_p_helmets)} worker(s) observed without hardhat in {active_zone} (image #{analysis.id if analysis else 'N/A'}).",
            "status": status,
            "confidence": round(max_conf, 3),
            "corrective_action": "Mandate certified Type I/II safety helmets prior to work zone entry.",
            "safety_event_id": _find_event_id("helmet")
        })
    elif worn_p_helmets:
        max_conf = max([float(d.get("confidence", 0.0)) for d in helmet_worn], default=0.80)
        assessments_data.append({
            "requirement": "Head Protection (Safety Hardhats / Helmets)",
            "standard_code": "US OSHA 29 CFR 1926.100 | India BOCW Rule 46 / IS 2925:1984 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"All {len(worn_p_helmets)} assessed worker(s) observed wearing hardhats in {active_zone}.",
            "status": "Compliant",
            "confidence": round(max_conf, 3),
            "corrective_action": "Maintain existing PPE gate checks.",
            "safety_event_id": None
        })
    else:
        assessments_data.append({
            "requirement": "Head Protection (Safety Hardhats / Helmets)",
            "standard_code": "US OSHA 29 CFR 1926.100 | India BOCW Rule 46 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Insufficient visual resolution or no workers visible in head region.",
            "status": "Unable to Verify",
            "confidence": None,
            "corrective_action": "Perform on-site supervisor visual spot check.",
            "safety_event_id": None
        })

    # Requirement 2: High-Visibility Safety Apparel (Vests)
    vest_worn = [d for d in detections if d.get("kind") == "ppe_worn" and "vest" in d.get("class_name", "").lower()]
    vest_missing = [d for d in detections if d.get("kind") == "ppe_missing" and "vest" in d.get("class_name", "").lower()]
    if vest_missing or (persons and any(p.get("vest") == "missing" for p in persons)):
        max_conf = max([float(d.get("confidence", 0.0)) for d in vest_missing], default=0.70)
        assessments_data.append({
            "requirement": "High-Visibility Safety Vest",
            "standard_code": "US OSHA 29 CFR 1926.201 / ANSI ISEA 107 | India BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"Worker(s) observed without high-visibility vest in {active_zone}.",
            "status": "Non-Compliant" if max_conf >= 0.45 else "Potential Violation",
            "confidence": round(max_conf, 3),
            "corrective_action": "Provide Class 2/3 reflective safety vests before work continues.",
            "safety_event_id": _find_event_id("vest")
        })
    elif vest_worn or (persons and any(p.get("vest") == "worn" for p in persons)):
        max_conf = max([float(d.get("confidence", 0.0)) for d in vest_worn], default=0.75)
        assessments_data.append({
            "requirement": "High-Visibility Safety Vest",
            "standard_code": "US OSHA 29 CFR 1926.201 / ANSI ISEA 107 | India BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"High-visibility safety vests observed on assessed workers in {active_zone}.",
            "status": "Compliant",
            "confidence": round(max_conf, 3),
            "corrective_action": "Continue routine high-visibility garment compliance checks.",
            "safety_event_id": None
        })
    else:
        assessments_data.append({
            "requirement": "High-Visibility Safety Vest",
            "standard_code": "US OSHA 29 CFR 1926.201 | India BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Torso visibility insufficient or no workers detected.",
            "status": "Unable to Verify",
            "confidence": None,
            "corrective_action": "Verify vest usage via site foreman checklist.",
            "safety_event_id": None
        })

    # Requirement 3: Hand Protection (Gloves)
    glove_worn = [d for d in detections if d.get("kind") == "ppe_worn" and "glove" in d.get("class_name", "").lower()]
    glove_missing = [d for d in detections if d.get("kind") == "ppe_missing" and "glove" in d.get("class_name", "").lower()]
    if glove_missing or (persons and any(p.get("gloves") == "missing" for p in persons)):
        max_conf = max([float(d.get("confidence", 0.0)) for d in glove_missing], default=0.65)
        assessments_data.append({
            "requirement": "Hand Protection (Protective Gloves)",
            "standard_code": "US OSHA 29 CFR 1926.95 | India IS 6994 / BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Material handling detected without protective gloves.",
            "status": "Potential Violation",
            "confidence": round(max_conf, 3),
            "corrective_action": "Issue task-specific cut/abrasion resistant gloves.",
            "safety_event_id": _find_event_id("ppe")
        })
    elif glove_worn or (persons and any(p.get("gloves") == "worn" for p in persons)):
        max_conf = max([float(d.get("confidence", 0.0)) for d in glove_worn], default=0.75)
        assessments_data.append({
            "requirement": "Hand Protection (Protective Gloves)",
            "standard_code": "US OSHA 29 CFR 1926.95 | India IS 6994 / BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Protective gloves visually confirmed on worker hands.",
            "status": "Compliant",
            "confidence": round(max_conf, 3),
            "corrective_action": "No corrective action required.",
            "safety_event_id": None
        })
    else:
        assessments_data.append({
            "requirement": "Hand Protection (Protective Gloves)",
            "standard_code": "US OSHA 29 CFR 1926.95 | India IS 6994 / BOCW Advisory",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Hands/gloves cannot be reliably confirmed from camera distance or angle.",
            "status": "Unable to Verify",
            "confidence": None,
            "corrective_action": "Confirm glove compliance during manual tool inspection.",
            "safety_event_id": None
        })

    # Requirement 4: Pedestrian-Vehicle Separation (Equipment Safety)
    det_persons = [d for d in detections if d.get("kind") == "person" or d.get("class_name", "").lower() in PERSON_KEYWORDS]
    det_vehicles = [d for d in detections if d.get("kind") == "vehicle" or any(v in d.get("class_name", "").lower() for v in VEHICLE_KEYWORDS)]
    conflict = False
    conflict_conf = 0.0
    for p in det_persons:
        for v in det_vehicles:
            if boxes_are_near_or_overlapping(p.get("bbox", [0, 0, 0, 0]), v.get("bbox", [0, 0, 0, 0])):
                conflict = True
                conflict_conf = round(min(float(p.get("confidence", 0.5)), float(v.get("confidence", 0.5))), 3)
                break
    if conflict:
        assessments_data.append({
            "requirement": "Pedestrian-Vehicle Traffic Separation",
            "standard_code": "US OSHA 29 CFR 1926.601 / 1926.602 | India BOCW Rule 88 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"Worker detected within close proximity of heavy vehicle/equipment in {active_zone}.",
            "status": "Potential Violation",
            "confidence": conflict_conf,
            "corrective_action": "Deploy physical barriers, spotters, and marked pedestrian corridors.",
            "safety_event_id": _find_event_id("proximity")
        })
    elif det_persons and det_vehicles:
        assessments_data.append({
            "requirement": "Pedestrian-Vehicle Traffic Separation",
            "standard_code": "US OSHA 29 CFR 1926.601 / 1926.602 | India BOCW Rule 88 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Workers and vehicles detected with safe spatial separation.",
            "status": "Compliant",
            "confidence": 0.80,
            "corrective_action": "Maintain physical separation markings.",
            "safety_event_id": None
        })
    else:
        assessments_data.append({
            "requirement": "Pedestrian-Vehicle Traffic Separation",
            "standard_code": "US OSHA 29 CFR 1926.601 | India BOCW Rule 88 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "No concurrent worker-vehicle traffic observed in frame.",
            "status": "Unable to Verify",
            "confidence": None,
            "corrective_action": "Verify traffic plan in logistics staging logs.",
            "safety_event_id": None
        })

    # Requirement 5: Fall Protection / Scaffolding Integrity
    has_ladder = any("ladder" in d.get("class_name", "").lower() for d in detections)
    if analysis is None and latest_obs and latest_obs.scaffold_inspection_status in ("overdue", "failed"):
        assessments_data.append({
            "requirement": "Fall Protection & Scaffold Certification",
            "standard_code": "US OSHA 29 CFR 1926.451 / 1926.501 | India BOCW Rule 188 / IS 3696 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": f"Latest site observation reports scaffold status: '{latest_obs.scaffold_inspection_status}'.",
            "status": "Non-Compliant" if latest_obs.scaffold_inspection_status == "failed" else "Potential Violation",
            "confidence": 1.0,
            "corrective_action": "Tag out scaffolding and complete certified competent-person inspection.",
            "safety_event_id": None
        })
    elif analysis is None and latest_obs and latest_obs.scaffold_inspection_status == "ok":
        assessments_data.append({
            "requirement": "Fall Protection & Scaffold Certification",
            "standard_code": "US OSHA 29 CFR 1926.451 / 1926.501 | India BOCW Rule 188 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": "Latest site observation confirms scaffold inspection status is 'ok'.",
            "status": "Compliant",
            "confidence": 0.90,
            "corrective_action": "Continue weekly scaffold inspection tagging.",
            "safety_event_id": None
        })
    else:
        assessments_data.append({
            "requirement": "Fall Protection & Scaffold Certification",
            "standard_code": "US OSHA 29 CFR 1926.501 | India BOCW Rule 188 (Advisory)",
            "jurisdiction": "US OSHA Reference / India BOCW Advisory",
            "observed_evidence": (
                "Ladder/elevated structure visible in frame; harness tie-off & guardrail certification cannot be legally confirmed from a single camera angle."
                if has_ladder else
                "Scaffold harness tie-off / guardrail certification cannot be verified from a single camera image."
            ),
            "status": "Unable to Verify",
            "confidence": None,
            "corrective_action": "Log physical scaffold inspection observation and harness tie-off verification.",
            "safety_event_id": None
        })

    # Persist ComplianceAssessment & AgentFinding records linked to image + session
    session_id = analysis.analysis_session_id if analysis else None
    persisted = []
    for item in assessments_data:
        ca = ComplianceAssessment(
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=item["safety_event_id"],
            agent_run_id=agent_run_id,
            requirement=item["requirement"],
            standard_code=item["standard_code"],
            jurisdiction=item["jurisdiction"],
            observed_evidence=item["observed_evidence"],
            status=item["status"],
            confidence=item["confidence"],
            corrective_action=item["corrective_action"]
        )
        db.add(ca)
        persisted.append(ca)

        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="safety_compliance",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=item["safety_event_id"],
            finding_type="compliance_check",
            title=f"{item['requirement']}: {item['status']}",
            severity="High" if item["status"] == "Non-Compliant" else ("Medium" if item["status"] == "Potential Violation" else "Low"),
            confidence=item["confidence"],
            summary=f"{item['observed_evidence']} ({item['standard_code']})",
            details=item
        )

    db.commit()

    # Compute real compliance score strictly over assessable requirements
    assessable = [a for a in assessments_data if a["status"] != "Unable to Verify"]
    compliant_count = sum(1 for a in assessable if a["status"] == "Compliant")
    non_compliant_count = sum(1 for a in assessable if a["status"] == "Non-Compliant")
    potential_count = sum(1 for a in assessable if a["status"] == "Potential Violation")
    unverified_count = sum(1 for a in assessments_data if a["status"] == "Unable to Verify")

    compliance_score = round((compliant_count / len(assessable)) * 100.0, 1) if assessable else None

    disclaimer = (
        "Image-based compliance assessment covers only visually assessable requirements on the inspected evidence; "
        "it does not constitute legal site-wide certification. US OSHA standards are used as reference benchmarks "
        "alongside advisory India BOCW/IS references."
    )
    summary = (
        f"Evaluated {len(assessments_data)} requirements ({len(assessable)} assessable, {unverified_count} unable to verify): "
        f"{compliant_count} Compliant, {non_compliant_count} Non-Compliant, {potential_count} Potential Violation(s). "
        + (f"Assessable compliance score: {compliance_score}%." if compliance_score is not None else "No assessable requirements in frame.")
    )

    return {
        "summary": summary,
        "compliance_score": compliance_score,
        "assessable_count": len(assessable),
        "compliant_count": compliant_count,
        "non_compliant_count": non_compliant_count,
        "potential_violation_count": potential_count,
        "unable_to_verify_count": unverified_count,
        "disclaimer": disclaimer,
        "assessments": assessments_data,
        "hazards_found": non_compliant_count + potential_count,
        "findings_count": len(assessments_data),
    }
