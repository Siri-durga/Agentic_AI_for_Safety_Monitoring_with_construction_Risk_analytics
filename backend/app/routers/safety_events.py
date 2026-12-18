from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    SafetyEvent, EventHistory, VisionAnalysis, Project, User,
    AgentRun, AgentFinding, ComplianceAssessment, InsuranceAssessment, Recommendation, Hazard
)
from app.schemas import (
    SafetyEventCreate, SafetyEventOut, SafetyEventProcessResponse,
    SafetyEventResolveRequest, EventHistoryOut, VisionAnalysisOut,
    AgentRunExtendedOut, AgentFindingOut, ComplianceAssessmentOut, InsuranceAssessmentOut,
    RecommendationOut, AlertOut, HazardOut
)
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access
from app.services.safety_agent import (
    register_and_process_safety_violation,
    resolve_safety_event,
    SUPPORTED_VIOLATION_CATEGORIES
)
from app.services.scoring import calculate_project_risk_score

router = APIRouter(prefix="/api/safety-events", tags=["safety-events"])


@router.get("/categories")
def get_supported_categories():
    """Returns supported violation categories for safety monitoring."""
    return {"categories": SUPPORTED_VIOLATION_CATEGORIES}


@router.post("", response_model=SafetyEventProcessResponse, status_code=status.HTTP_201_CREATED)
def create_safety_event(
    payload: SafetyEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, payload.project_id, require_write=True)

    result = register_and_process_safety_violation(
        db=db,
        project_id=payload.project_id,
        worker_id=payload.worker_id,
        zone=payload.zone,
        violation_category=payload.violation_category,
        risk_level=payload.risk_level or "Medium",
        evidence_ref=payload.evidence_ref,
        source=payload.source or "safety_agent",
        timestamp=payload.timestamp,
        custom_event_id=payload.custom_event_id
    )

    return SafetyEventProcessResponse(
        event=SafetyEventOut.model_validate(result["event"]),
        evaluation=result["evaluation"],
        alert=result["alert"],
        is_new_alert=result["is_new_alert"]
    )


@router.get("", response_model=List[SafetyEventOut])
def get_safety_events(
    project_id: Optional[int] = Query(None),
    zone: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    violation_category: Optional[str] = Query(None),
    worker_id: Optional[str] = Query(None),
    event_status: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(SafetyEvent)

    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(SafetyEvent.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(SafetyEvent.project_id.in_(accessible_ids))

    if zone:
        query = query.filter(SafetyEvent.zone == zone)
    if risk_level:
        query = query.filter(SafetyEvent.risk_level == risk_level)
    if violation_category:
        query = query.filter(SafetyEvent.violation_category == violation_category)
    if worker_id:
        query = query.filter(SafetyEvent.worker_id == worker_id)
    if event_status:
        query = query.filter(SafetyEvent.event_status == event_status)
    if source:
        query = query.filter(SafetyEvent.source == source)
    if start_date:
        query = query.filter(SafetyEvent.timestamp >= start_date)
    if end_date:
        query = query.filter(SafetyEvent.timestamp <= end_date)

    return query.order_by(SafetyEvent.timestamp.desc()).offset(offset).limit(limit).all()


@router.get("/{event_id}", response_model=SafetyEventOut)
def get_single_safety_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety event not found.")
    verify_project_access(db, current_user, event.project_id, require_write=False)
    return event


@router.get("/{event_id}/details")
def get_safety_event_full_traceability(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Returns full end-to-end evidence chain for an event:
    Original image -> Annotated image -> Detections -> Agent findings -> Risk assessment ->
    Compliance findings -> Insurance assessment -> Recommendations -> History.
    """
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety event not found.")
    project = verify_project_access(db, current_user, event.project_id, require_write=False)

    analysis = None
    if event.vision_analysis_id:
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == event.vision_analysis_id).first()

    findings_q = db.query(AgentFinding).filter(AgentFinding.project_id == event.project_id)
    if analysis:
        findings_q = findings_q.filter(AgentFinding.vision_analysis_id == analysis.id)
    findings = findings_q.order_by(AgentFinding.created_at.desc()).all()

    comp_q = db.query(ComplianceAssessment).filter(ComplianceAssessment.project_id == event.project_id)
    if analysis:
        comp_q = comp_q.filter(ComplianceAssessment.vision_analysis_id == analysis.id)
    compliance = comp_q.order_by(ComplianceAssessment.created_at.desc()).all()

    ins_q = db.query(InsuranceAssessment).filter(InsuranceAssessment.project_id == event.project_id)
    if analysis:
        ins_q = ins_q.filter(InsuranceAssessment.vision_analysis_id == analysis.id)
    insurance = ins_q.order_by(InsuranceAssessment.created_at.desc()).all()

    rec_q = db.query(Recommendation).filter(Recommendation.project_id == event.project_id)
    if analysis:
        rec_q = rec_q.filter(Recommendation.vision_analysis_id == analysis.id)
    recommendations = rec_q.order_by(Recommendation.created_at.desc()).all()

    history = db.query(EventHistory).filter(
        EventHistory.safety_event_id == event.id
    ).order_by(EventHistory.created_at.asc()).all()

    if analysis:
        scoped_hazards = db.query(Hazard).filter(
            Hazard.project_id == project.id,
            Hazard.vision_analysis_id == analysis.id
        ).all()
        runs = db.query(AgentRun).filter(
            AgentRun.project_id == project.id,
            AgentRun.vision_analysis_id == analysis.id,
            AgentRun.agent_name != "central_orchestrator"
        ).order_by(AgentRun.started_at.desc()).all()
    else:
        scoped_hazards = db.query(Hazard).filter(
            Hazard.project_id == project.id,
            Hazard.id == event.hazard_id
        ).all() if event.hazard_id else []
        runs = []

    all_project_hazards = db.query(Hazard).filter(Hazard.project_id == project.id).all()
    image_risk_info = calculate_project_risk_score(scoped_hazards) if scoped_hazards else calculate_project_risk_score(all_project_hazards)
    project_risk_info = calculate_project_risk_score(all_project_hazards)

    return {
        "event": SafetyEventOut.model_validate(event),
        "project": {
            "id": project.id,
            "name": project.name,
            "location": project.location,
            "status": project.status,
            "risk_score": image_risk_info["score"],
            "risk_band": image_risk_info["band"],
            "project_risk_score": project_risk_info["score"],
            "project_risk_band": project_risk_info["band"],
        },
        "vision_analysis": VisionAnalysisOut.model_validate(analysis) if analysis else None,
        "alert": AlertOut.model_validate(event.alert) if event.alert else None,
        "agent_runs": [AgentRunExtendedOut.model_validate(r) for r in runs],
        "agent_findings": [AgentFindingOut.model_validate(f) for f in findings],
        "compliance_assessments": [ComplianceAssessmentOut.model_validate(c) for c in compliance],
        "insurance_assessments": [InsuranceAssessmentOut.model_validate(i) for i in insurance],
        "recommendations": [RecommendationOut.model_validate(r) for r in recommendations],
        "hazards": [HazardOut.model_validate(h) for h in scoped_hazards if h.status != "Resolved"],
        "history": [EventHistoryOut.model_validate(h) for h in history],
    }


@router.get("/{event_id}/history", response_model=List[EventHistoryOut])
def get_event_history(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety event not found.")
    verify_project_access(db, current_user, event.project_id, require_write=False)
    return db.query(EventHistory).filter(
        EventHistory.safety_event_id == event_id
    ).order_by(EventHistory.created_at.asc()).all()


@router.patch("/{event_id}/resolve", response_model=SafetyEventOut)
def resolve_event_endpoint(
    event_id: str,
    payload: SafetyEventResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety event not found.")
    verify_project_access(
        db, current_user, event.project_id,
        require_write=True,
        allowed_write_roles=["Admin", "Safety Officer", "Project Manager"]
    )
    return resolve_safety_event(
        db=db,
        event_id=event_id,
        officer_name=current_user.name,
        resolution_notes=payload.resolution_notes,
        actor_user_id=current_user.id
    )
