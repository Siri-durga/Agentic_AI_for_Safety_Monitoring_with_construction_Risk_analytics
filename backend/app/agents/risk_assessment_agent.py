from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.models import Project, Hazard, Incident, SafetyEvent, SiteObservation, AgentRun
from app.agents.base import save_agent_finding, get_latest_vision_analysis
from app.services.scoring import (
    calculate_hazard_score,
    calculate_project_risk_score,
    get_risk_band
)
from app.services.rules import evaluate_observation_rules
from app.services.vision import classify_detections


def run_risk_assessment_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    AGENT 2: RISK ASSESSMENT AGENT
    Consumes findings from Site Monitoring Agent + existing hazards, events, and incidents.
    Calculates deterministic hazard scores (severity * likelihood) and project site risk score (0-100)
    with full transparent reasoning for every hazard.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    active_zone = (analysis.zone if analysis and analysis.zone else None) or "General Site Area"
    session_id = analysis.analysis_session_id if analysis else None

    if analysis:
        # Image-scoped mode: strictly isolate Risk Assessment to THIS image's hazards, events & monitoring run
        existing_image_hazards = db.query(Hazard).filter(
            Hazard.project_id == project_id,
            Hazard.vision_analysis_id == analysis.id
        ).all()
        image_open_titles = {h.title for h in existing_image_hazards if h.status != "Resolved"}

        mon_q = db.query(AgentRun).filter(
            AgentRun.project_id == project_id,
            AgentRun.vision_analysis_id == analysis.id,
            AgentRun.agent_name == "site_monitoring",
            AgentRun.status == "completed"
        )
        monitoring_run = mon_q.order_by(AgentRun.started_at.desc()).first()

        image_events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.vision_analysis_id == analysis.id,
            SafetyEvent.source != "sample_simulation"
        ).all()
        repeat_events = [e for e in image_events if (e.repeat_count or 1) > 1]

        newly_created_hazards: List[Hazard] = []
        if analysis.detections:
            h_cands, _ = classify_detections(analysis.detections, project_id, image_open_titles)
            for cand in h_cands:
                sev = cand["severity"]
                lik = cand["likelihood"]
                if repeat_events and cand["category"] == "PPE":
                    lik = min(5, lik + 1)
                h = Hazard(
                    project_id=project_id,
                    vision_analysis_id=analysis.id,
                    analysis_session_id=session_id,
                    title=cand["title"],
                    category=cand["category"],
                    zone=active_zone,
                    severity=sev,
                    likelihood=lik,
                    status="Open",
                    description=cand.get("description") or f"Identified from Vision Analysis #{analysis.id} ({analysis.image_uid}) in {active_zone}.",
                    source="vision",
                    hazard_score=calculate_hazard_score(sev, lik),
                    recommendation=cand.get("recommendation") or "Implement immediate corrective controls and PPE verification."
                )
                db.add(h)
                db.flush()
                newly_created_hazards.append(h)
                image_open_titles.add(h.title)

        db.commit()

        # Scoped image hazards vs separated historical project total
        scoped_hazards = db.query(Hazard).filter(
            Hazard.project_id == project_id,
            Hazard.vision_analysis_id == analysis.id
        ).all()
        image_score_result = calculate_project_risk_score(scoped_hazards)
        all_project_hazards = db.query(Hazard).filter(Hazard.project_id == project_id).all()
        project_score_result = calculate_project_risk_score(all_project_hazards)
        active_hazards = [h for h in scoped_hazards if h.status != "Resolved"]
        project_score = image_score_result["score"]
        project_band = image_score_result["band"]
        open_hazards_count = image_score_result["open_hazards"]
        top_category = image_score_result["top_category"]
    else:
        existing_hazards = db.query(Hazard).filter(Hazard.project_id == project_id).all()
        open_titles = {h.title for h in existing_hazards if h.status != "Resolved"}

        monitoring_run = db.query(AgentRun).filter(
            AgentRun.project_id == project_id,
            AgentRun.agent_name == "site_monitoring",
            AgentRun.status == "completed"
        ).order_by(AgentRun.started_at.desc()).first()

        events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.source != "sample_simulation"
        ).all()
        repeat_events = [e for e in events if (e.repeat_count or 1) > 1]

        newly_created_hazards = []
        latest_obs = db.query(SiteObservation).filter(
            SiteObservation.project_id == project_id
        ).order_by(SiteObservation.observed_at.desc()).first()
        if latest_obs:
            obs_cands = evaluate_observation_rules(latest_obs, open_titles)
            for cand in obs_cands:
                h = Hazard(
                    project_id=project_id,
                    vision_analysis_id=None,
                    title=cand["title"],
                    category=cand["category"],
                    zone=active_zone,
                    severity=cand["severity"],
                    likelihood=cand["likelihood"],
                    status="Open",
                    description=cand["description"],
                    source="rule_engine",
                    hazard_score=cand["hazard_score"],
                    recommendation=cand["recommendation"]
                )
                db.add(h)
                db.flush()
                newly_created_hazards.append(h)
                open_titles.add(h.title)

        db.commit()

        all_project_hazards = db.query(Hazard).filter(Hazard.project_id == project_id).all()
        project_score_result = calculate_project_risk_score(all_project_hazards)
        image_score_result = project_score_result
        active_hazards = [h for h in all_project_hazards if h.status != "Resolved"]
        project_score = project_score_result["score"]
        project_band = project_score_result["band"]
        open_hazards_count = project_score_result["open_hazards"]
        top_category = project_score_result["top_category"]
    active_hazards_sorted = sorted(active_hazards, key=lambda x: x.hazard_score, reverse=True)

    hazard_explanations = []
    for h in active_hazards_sorted:
        band = get_risk_band(min(100, round((h.hazard_score / 25.0) * 100)))
        reasoning = (
            f"Severity {h.severity}/5 × Likelihood {h.likelihood}/5 = {h.hazard_score}/25 "
            f"(source: {h.source}"
            + (f", zone: {h.zone}" if h.zone else "")
            + (f", repeat events on site: {len(repeat_events)}" if repeat_events else "")
            + ")."
        )
        explanation = {
            "hazard_id": h.id,
            "hazard": h.title,
            "category": h.category,
            "zone": h.zone or active_zone,
            "severity": h.severity,
            "likelihood": h.likelihood,
            "calculated_score": h.hazard_score,
            "risk_classification": band,
            "reasoning": reasoning,
            "recommended_mitigation": h.recommendation or "Assign supervisor to mitigate and close hazard."
        }
        hazard_explanations.append(explanation)

    # Record top findings in AgentFinding table
    for exp in hazard_explanations[:5]:
        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="risk_assessment",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            finding_type="risk_evaluation",
            title=f"{exp['hazard']} (Score {exp['calculated_score']}/25)",
            severity="High" if exp["calculated_score"] >= 15 else ("Medium" if exp["calculated_score"] >= 8 else "Low"),
            confidence=1.0,
            summary=exp["reasoning"],
            details=exp
        )

    incidents_count = db.query(Incident).filter(Incident.project_id == project_id).count()
    scope_label = f"Image #{analysis.id} ({analysis.image_uid})" if analysis else f"Project '{project.name}'"
    summary = (
        f"{scope_label} risk score is {project_score}/100 ({project_band} band) across "
        f"{open_hazards_count} active hazard(s) and {len(repeat_events)} repeat safety event(s)."
        + (f" (Historical project-wide score: {project_score_result['score']}/100.)" if analysis else "")
    )
    db.commit()

    return {
        "summary": summary,
        "vision_analysis_id": analysis.id if analysis else None,
        "analysis_session_id": session_id,
        "risk_score": project_score,
        "risk_band": project_band,
        "image_risk_score": image_score_result["score"],
        "image_risk_band": image_score_result["band"],
        "project_historical_risk_score": project_score_result["score"],
        "project_historical_risk_band": project_score_result["band"],
        "open_hazards": open_hazards_count,
        "top_category": top_category,
        "newly_created_hazards": len(newly_created_hazards),
        "repeat_violations_count": len(repeat_events),
        "historical_incidents_count": incidents_count,
        "monitoring_run_id": monitoring_run.id if monitoring_run else None,
        "hazard_explanations": hazard_explanations,
        "hazards_found": len(newly_created_hazards),
        "findings_count": len(hazard_explanations),
    }
