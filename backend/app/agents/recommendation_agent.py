import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Project, Hazard, SafetyEvent, ComplianceAssessment, InsuranceAssessment,
    Recommendation, CorrectiveAction, AgentFinding
)
from app.agents.base import save_agent_finding, get_latest_vision_analysis

logger = logging.getLogger("recommendation_agent")


def _try_llm_polish(actions_summary: str) -> Optional[str]:
    """Optional LLM synthesis with strict timeout & silent fallback to deterministic rationale."""
    try:
        if settings.LLM_PROVIDER == "anthropic" and settings.ANTHROPIC_API_KEY:
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(
                api_key=settings.ANTHROPIC_API_KEY,
                model_name="claude-3-haiku-20240307",
                temperature=0.1,
                timeout=8
            )
            res = llm.invoke(
                f"Summarize these construction safety corrective actions into one concise executive directive:\n{actions_summary}"
            )
            return res.content.strip()
        elif settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                model_name="gpt-4o-mini",
                temperature=0.1,
                timeout=8
            )
            res = llm.invoke(
                f"Summarize these construction safety corrective actions into one concise executive directive:\n{actions_summary}"
            )
            return res.content.strip()
    except Exception as e:
        logger.warning(f"[Recommendation Agent] LLM call skipped/failed, using deterministic recommendations: {e}")
    return None


def run_recommendation_agent(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int],
    agent_run_id: int
) -> Dict[str, Any]:
    """
    SPECIALIZED AGENT: RECOMMENDATION AGENT
    Combines findings from Site Monitoring, Risk Assessment, Safety Compliance, Insurance Risk,
    Worker Safety, and Incident Intelligence into prioritized, role-assigned corrective actions.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    analysis = get_latest_vision_analysis(db, project_id, vision_analysis_id)
    session_id = analysis.analysis_session_id if analysis else None

    # Clear prior recommendations/actions generated for this exact vision_analysis_id on retry
    if analysis:
        existing_recs = db.query(Recommendation).filter(
            Recommendation.vision_analysis_id == analysis.id
        ).all()
        for r in existing_recs:
            db.delete(r)
        db.flush()

        events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.vision_analysis_id == analysis.id,
            SafetyEvent.event_status != "resolved",
            SafetyEvent.source != "sample_simulation"
        ).order_by(SafetyEvent.timestamp.desc()).all()

        hazards = db.query(Hazard).filter(
            Hazard.project_id == project_id,
            Hazard.vision_analysis_id == analysis.id,
            Hazard.status != "Resolved"
        ).order_by(Hazard.hazard_score.desc()).all()

        compliance_issues = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.project_id == project_id,
            ComplianceAssessment.vision_analysis_id == analysis.id,
            ComplianceAssessment.status.in_(["Non-Compliant", "Potential Violation"])
        ).all()

        insurance_elevated = db.query(InsuranceAssessment).filter(
            InsuranceAssessment.project_id == project_id,
            InsuranceAssessment.vision_analysis_id == analysis.id,
            InsuranceAssessment.exposure_level.in_(["Elevated", "Critical"])
        ).all()
    else:
        events = db.query(SafetyEvent).filter(
            SafetyEvent.project_id == project_id,
            SafetyEvent.event_status != "resolved",
            SafetyEvent.source != "sample_simulation"
        ).order_by(SafetyEvent.timestamp.desc()).all()

        hazards = db.query(Hazard).filter(
            Hazard.project_id == project_id,
            Hazard.status != "Resolved"
        ).order_by(Hazard.hazard_score.desc()).all()

        compliance_issues = db.query(ComplianceAssessment).filter(
            ComplianceAssessment.project_id == project_id,
            ComplianceAssessment.status.in_(["Non-Compliant", "Potential Violation"])
        ).all()

        insurance_elevated = db.query(InsuranceAssessment).filter(
            InsuranceAssessment.project_id == project_id,
            InsuranceAssessment.exposure_level.in_(["Elevated", "Critical"])
        ).all()

    recs_to_create: List[Dict[str, Any]] = []
    seen_titles = set()

    # 1. Immediate actions from active high-risk SafetyEvents
    for ev in events:
        if analysis and ev.vision_analysis_id and ev.vision_analysis_id != analysis.id:
            continue
        title = f"Resolve {ev.violation_category} in {ev.zone}"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        priority = "Immediate" if ev.risk_level == "High" else ("High" if ev.risk_level == "Medium" else "Medium")
        recs_to_create.append({
            "source_agent": "incident_intelligence",
            "priority": priority,
            "action_title": title,
            "rationale": f"Triggered by Safety Event {ev.id} ({ev.risk_level} risk, repeat_count={ev.repeat_count or 1}). {ev.decision_reason or ''}",
            "responsible_role": "Safety Officer",
            "safety_event_id": ev.id
        })

    # 2. Actions from Non-Compliant / Potential Violation compliance assessments
    for ci in compliance_issues:
        if analysis and ci.vision_analysis_id and ci.vision_analysis_id != analysis.id:
            continue
        title = f"Remediate {ci.requirement}"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        recs_to_create.append({
            "source_agent": "safety_compliance",
            "priority": "Immediate" if ci.status == "Non-Compliant" else "High",
            "action_title": title,
            "rationale": f"{ci.status} against {ci.standard_code}. Evidence: {ci.observed_evidence}",
            "responsible_role": "Safety Officer",
            "safety_event_id": ci.safety_event_id
        })

    # 3. Actions from top active Hazards
    for h in hazards[:4]:
        title = f"Mitigate Hazard: {h.title}"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        recs_to_create.append({
            "source_agent": "risk_assessment",
            "priority": "Immediate" if h.hazard_score >= 16 else ("High" if h.hazard_score >= 10 else "Medium"),
            "action_title": title,
            "rationale": f"Hazard score {h.hazard_score}/25 ({h.category}). {h.recommendation or ''}",
            "responsible_role": "Project Manager" if h.category in ("Equipment", "Excavation", "Working at Height") else "Safety Officer",
            "safety_event_id": None
        })

    # 4. Actions from Insurance Risk Exposure
    for ia in insurance_elevated:
        if analysis and ia.vision_analysis_id and ia.vision_analysis_id != analysis.id:
            continue
        title = f"Reduce {ia.exposure_category} Loss Exposure"
        if title in seen_titles:
            continue
        seen_titles.add(title)
        recs_to_create.append({
            "source_agent": "insurance_risk",
            "priority": "High" if ia.exposure_level == "Elevated" else "Immediate",
            "action_title": title,
            "rationale": ia.reasoning,
            "responsible_role": "Project Manager",
            "safety_event_id": ia.safety_event_id
        })

    # Persist Recommendation + linked CorrectiveAction rows
    created_recs = []
    for item in recs_to_create:
        rec = Recommendation(
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=item["safety_event_id"],
            agent_run_id=agent_run_id,
            source_agent=item["source_agent"],
            priority=item["priority"],
            action_title=item["action_title"],
            rationale=item["rationale"],
            responsible_role=item["responsible_role"],
            status="Open"
        )
        db.add(rec)
        db.flush()

        ca = CorrectiveAction(
            recommendation_id=rec.id,
            safety_event_id=item["safety_event_id"],
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            project_id=project_id,
            assigned_to_role=item["responsible_role"],
            title=item["action_title"],
            description=item["rationale"],
            status="Pending"
        )
        db.add(ca)

        save_agent_finding(
            db=db,
            agent_run_id=agent_run_id,
            agent_name="recommendation",
            project_id=project_id,
            vision_analysis_id=analysis.id if analysis else None,
            analysis_session_id=session_id,
            safety_event_id=item["safety_event_id"],
            finding_type="prioritized_recommendation",
            title=f"[{item['priority']}] {item['action_title']}",
            severity="High" if item["priority"] in ("Immediate", "High") else "Medium",
            confidence=1.0,
            summary=f"Owner: {item['responsible_role']}. {item['rationale']}",
            details=item
        )
        created_recs.append(item)

    db.commit()

    executive_directive = None
    if created_recs:
        bullet_str = "\n".join(f"- [{r['priority']}] {r['action_title']}" for r in created_recs[:5])
        executive_directive = _try_llm_polish(bullet_str)

    summary = (
        executive_directive
        or f"Synthesized {len(created_recs)} prioritized corrective action(s) across monitoring, risk, compliance, and insurance findings."
    )

    return {
        "summary": summary,
        "recommendations_count": len(created_recs),
        "recommendations": created_recs,
        "hazards_found": len(created_recs),
        "findings_count": len(created_recs),
    }
