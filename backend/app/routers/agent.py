from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AgentRun, AgentFinding, Project, Hazard, Alert, User,
    VisionAnalysis, SafetyEvent, ComplianceAssessment, InsuranceAssessment,
    Recommendation, CorrectiveAction
)
from app.schemas import (
    AgentRunOut, AgentRunResponse, AgentNodeStep, HazardOut, AlertOut,
    AgentRunExtendedOut, AgentFindingOut, ComplianceAssessmentOut,
    InsuranceAssessmentOut, RecommendationOut, CorrectiveActionOut, CorrectiveActionUpdate,
    to_utc_iso
)
from app.agents.site_risk_agent import run_site_risk_agent
from app.agents.base import AGENT_REGISTRY, execute_agent_with_tracking
from app.agents.orchestrator import (
    AGENT_RUNNERS, run_central_orchestration, retry_single_agent
)
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access

router = APIRouter(tags=["agent"])


# ---------------------------------------------------------
# BACKWARDS-COMPATIBLE MILESTONE 1 ENDPOINTS (/api/agent/*)
# ---------------------------------------------------------

@router.get("/api/agent/runs", response_model=List[AgentRunOut])
def get_agent_runs(
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(AgentRun)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(AgentRun.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(AgentRun.project_id.in_(accessible_ids))
    return query.order_by(AgentRun.started_at.desc()).limit(50).all()


@router.post("/api/agent/run/{project_id}", response_model=AgentRunResponse)
def trigger_site_risk_agent(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=True)

    final_state = run_site_risk_agent(project_id, db)
    run_id = final_state.get("run_id")

    agent_run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not agent_run:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Agent run failed to persist.")

    steps = [
        AgentNodeStep(
            node=s["node"],
            status=s["status"],
            message=s["message"],
            timestamp=datetime.fromisoformat(s["timestamp"])
        )
        for s in final_state.get("steps", [])
    ]

    new_hazards_list = [HazardOut.model_validate(h) for h in db.query(Hazard).filter(
        Hazard.project_id == project_id,
        Hazard.source == "agent"
    ).order_by(Hazard.created_at.desc()).limit(len(final_state.get("new_hazards", []))).all()]

    new_alerts_list = [AlertOut.model_validate(a) for a in db.query(Alert).filter(
        Alert.project_id == project_id
    ).order_by(Alert.created_at.desc()).limit(len(final_state.get("new_alerts", []))).all()]

    return AgentRunResponse(
        agent_run=AgentRunOut.model_validate(agent_run),
        new_hazards=new_hazards_list,
        new_alerts=new_alerts_list,
        steps=steps
    )


# ---------------------------------------------------------
# MULTI-AGENT ORCHESTRATOR & INDIVIDUAL AGENT ENDPOINTS
# ---------------------------------------------------------

@router.get("/api/agents/overview")
def get_all_agents_overview(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    image_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    target_va_id = vision_analysis_id if vision_analysis_id is not None else image_id
    target_va = None
    if target_va_id is not None:
        target_va = db.query(VisionAnalysis).filter(VisionAnalysis.id == target_va_id).first()
        if not target_va:
            raise HTTPException(status_code=404, detail=f"Image analysis #{target_va_id} not found.")
        if target_va.project_id:
            verify_project_access(db, current_user, target_va.project_id, require_write=False)
        project_id = target_va.project_id
    elif analysis_session_id:
        target_va = db.query(VisionAnalysis).filter(VisionAnalysis.analysis_session_id == analysis_session_id).first()
        if not target_va:
            raise HTTPException(status_code=404, detail=f"Analysis session '{analysis_session_id}' not found.")
        if target_va.project_id:
            verify_project_access(db, current_user, target_va.project_id, require_write=False)
        project_id = target_va.project_id
        target_va_id = target_va.id

    accessible_ids = get_accessible_project_ids(db, current_user)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        scope_ids = [project_id]
    else:
        scope_ids = accessible_ids

    cards = []
    for agent_key, meta in AGENT_REGISTRY.items():
        q = db.query(AgentRun).filter(AgentRun.agent_name == agent_key)
        if target_va_id is not None:
            q = q.filter(AgentRun.vision_analysis_id == target_va_id)
        elif scope_ids is not None:
            if not scope_ids:
                q = q.filter(AgentRun.project_id == -1)
            else:
                q = q.filter(AgentRun.project_id.in_(scope_ids))
        latest = q.order_by(AgentRun.started_at.desc()).first()
        total_runs = q.count()
        cards.append({
            "agent_name": agent_key,
            "display_name": meta["display_name"],
            "description": meta["description"],
            "route": meta["route"],
            "status": latest.status if latest else "idle",
            "last_execution_at": to_utc_iso(latest.started_at) if latest else None,
            "agent_started_at": to_utc_iso(latest.started_at) if latest else None,
            "agent_completed_at": to_utc_iso(latest.finished_at) if latest else None,
            "duration_ms": latest.duration_ms if latest else 0,
            "project_id": latest.project_id if latest else None,
            "vision_analysis_id": latest.vision_analysis_id if latest else None,
            "analysis_session_id": latest.analysis_session_id if latest else None,
            "summary": latest.summary if latest else "No execution recorded yet.",
            "error_message": latest.error_message if latest else None,
            "retry_count": latest.retry_count if latest else 0,
            "total_runs": total_runs,
        })

    orch_q = db.query(AgentRun).filter(AgentRun.agent_name == "central_orchestrator")
    if target_va_id is not None:
        orch_q = orch_q.filter(AgentRun.vision_analysis_id == target_va_id)
    elif scope_ids is not None:
        orch_q = orch_q.filter(AgentRun.project_id.in_(scope_ids) if scope_ids else AgentRun.project_id == -1)
    orch_runs = orch_q.order_by(AgentRun.started_at.desc()).limit(10).all()

    return {
        "vision_analysis_id": target_va_id,
        "analysis_session_id": target_va.analysis_session_id if target_va else None,
        "agents": cards,
        "orchestrator_runs": [AgentRunExtendedOut.model_validate(r) for r in orch_runs],
    }


@router.get("/api/agents/{agent_name}/dashboard")
def get_individual_agent_dashboard(
    agent_name: str,
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    image_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    scope: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Returns live dashboard data for an individual specialized agent.
    Supports strict isolation by vision_analysis_id / image_id / analysis_session_id & project_id.
    When an image or session is specified, zero cross-image results are returned.
    """
    if agent_name not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found.")

    requested_va_id = vision_analysis_id if vision_analysis_id is not None else image_id
    selected_image = None
    if requested_va_id is not None:
        selected_image = db.query(VisionAnalysis).filter(VisionAnalysis.id == requested_va_id).first()
        if not selected_image:
            raise HTTPException(status_code=404, detail=f"Image #{requested_va_id} not found.")
        if selected_image.project_id:
            verify_project_access(db, current_user, selected_image.project_id, require_write=False)
        if project_id is not None and selected_image.project_id != project_id:
            raise HTTPException(status_code=404, detail=f"Image #{requested_va_id} does not belong to Project #{project_id}.")
        project_id = selected_image.project_id
    elif analysis_session_id:
        selected_image = db.query(VisionAnalysis).filter(VisionAnalysis.analysis_session_id == analysis_session_id).first()
        if not selected_image:
            raise HTTPException(status_code=404, detail=f"Analysis session '{analysis_session_id}' not found.")
        if selected_image.project_id:
            verify_project_access(db, current_user, selected_image.project_id, require_write=False)
        if project_id is not None and selected_image.project_id != project_id:
            raise HTTPException(status_code=404, detail=f"Session '{analysis_session_id}' does not belong to Project #{project_id}.")
        project_id = selected_image.project_id

    accessible_ids = get_accessible_project_ids(db, current_user)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        scope_ids = [project_id]
    else:
        scope_ids = accessible_ids

    def _scope(query, model_cls):
        if scope_ids is not None:
            if not scope_ids:
                return query.filter(model_cls.project_id == -1)
            return query.filter(model_cls.project_id.in_(scope_ids))
        return query

    available_images_rows = _scope(db.query(VisionAnalysis), VisionAnalysis).order_by(
        VisionAnalysis.uploaded_at.desc(), VisionAnalysis.created_at.desc()
    ).limit(30).all()

    # In explicit 'overview' mode without selected image, return project historical overview without locking onto an image
    view_scope = "image_session"
    if selected_image is None:
        if scope == "overview":
            view_scope = "project_overview"
        elif available_images_rows:
            selected_image = available_images_rows[0]
        else:
            view_scope = "project_overview"

    def _image_or_project_scope(query, model_cls):
        q = _scope(query, model_cls)
        if selected_image is not None and hasattr(model_cls, "vision_analysis_id"):
            q = q.filter(model_cls.vision_analysis_id == selected_image.id)
        return q

    runs = _image_or_project_scope(
        db.query(AgentRun).filter(AgentRun.agent_name == agent_name),
        AgentRun
    ).order_by(AgentRun.started_at.desc()).limit(20).all()
    latest_run = runs[0] if runs else None

    findings = _image_or_project_scope(
        db.query(AgentFinding).filter(AgentFinding.agent_name == agent_name),
        AgentFinding
    ).order_by(AgentFinding.created_at.desc()).limit(30).all()

    events = _image_or_project_scope(
        db.query(SafetyEvent).filter(SafetyEvent.source != "sample_simulation"),
        SafetyEvent
    ).order_by(SafetyEvent.timestamp.desc()).limit(25).all()

    domain_data: Dict[str, Any] = {}
    if agent_name == "safety_compliance":
        comp_rows = _image_or_project_scope(db.query(ComplianceAssessment), ComplianceAssessment).order_by(ComplianceAssessment.created_at.desc()).limit(40).all()
        assessable = [c for c in comp_rows if c.status != "Unable to Verify"]
        compliant_cnt = sum(1 for c in assessable if c.status == "Compliant")
        domain_data = {
            "compliance_score": round((compliant_cnt / len(assessable)) * 100.0, 1) if assessable else None,
            "assessable_count": len(assessable),
            "compliant_count": compliant_cnt,
            "non_compliant_count": sum(1 for c in assessable if c.status == "Non-Compliant"),
            "potential_violation_count": sum(1 for c in assessable if c.status == "Potential Violation"),
            "unable_to_verify_count": sum(1 for c in comp_rows if c.status == "Unable to Verify"),
            "assessments": [ComplianceAssessmentOut.model_validate(c) for c in comp_rows],
        }
    elif agent_name == "insurance_risk":
        ins_rows = _image_or_project_scope(db.query(InsuranceAssessment), InsuranceAssessment).order_by(InsuranceAssessment.created_at.desc()).limit(30).all()
        domain_data = {
            "assessments": [InsuranceAssessmentOut.model_validate(i) for i in ins_rows],
            "policy_status": ins_rows[0].policy_status if ins_rows else "Policy information unavailable (no policy configured)",
        }
    elif agent_name == "recommendation":
        recs = _image_or_project_scope(db.query(Recommendation), Recommendation).order_by(Recommendation.created_at.desc()).limit(30).all()
        actions = _image_or_project_scope(db.query(CorrectiveAction), CorrectiveAction).order_by(CorrectiveAction.created_at.desc()).limit(30).all()
        domain_data = {
            "recommendations": [RecommendationOut.model_validate(r) for r in recs],
            "corrective_actions": [CorrectiveActionOut.model_validate(a) for a in actions],
        }
    elif agent_name == "risk_assessment":
        hazards = _image_or_project_scope(db.query(Hazard), Hazard).order_by(Hazard.hazard_score.desc()).limit(30).all()
        domain_data = {
            "hazards": [HazardOut.model_validate(h) for h in hazards],
        }

    meta = AGENT_REGISTRY[agent_name]
    project_obj = None
    target_pid = (
        selected_image.project_id if selected_image else None
    ) or (latest_run.project_id if latest_run else None) or project_id or (scope_ids[0] if scope_ids else None)
    if target_pid:
        project_obj = db.query(Project).filter(Project.id == target_pid).first()

    selected_image_payload = {
        "id": selected_image.id,
        "image_uid": selected_image.image_uid or f"IMG-{selected_image.id:05d}",
        "analysis_session_id": selected_image.analysis_session_id or f"SESSION-{selected_image.id:05d}",
        "project_id": selected_image.project_id,
        "original_path": selected_image.original_path,
        "annotated_path": selected_image.annotated_path,
        "zone": selected_image.zone,
        "orchestration_status": selected_image.orchestration_status,
        "summary": selected_image.summary,
        "detections": selected_image.detections,
        "uploaded_at": to_utc_iso(selected_image.uploaded_at or selected_image.created_at),
        "analysis_started_at": to_utc_iso(selected_image.analysis_started_at or selected_image.created_at),
        "analysis_completed_at": to_utc_iso(selected_image.analysis_completed_at),
        "created_at": to_utc_iso(selected_image.created_at),
    } if selected_image else None

    return {
        "view_scope": view_scope,
        "agent": {
            "agent_name": agent_name,
            "display_name": meta["display_name"],
            "description": meta["description"],
            "status": latest_run.status if latest_run else "idle",
            "last_execution_at": to_utc_iso(latest_run.started_at) if latest_run else None,
            "agent_started_at": to_utc_iso(latest_run.started_at) if latest_run else None,
            "agent_completed_at": to_utc_iso(latest_run.finished_at) if latest_run else None,
            "duration_ms": latest_run.duration_ms if latest_run else 0,
            "error_message": latest_run.error_message if latest_run else None,
            "retry_count": latest_run.retry_count if latest_run else 0,
            "summary": latest_run.summary if latest_run else None,
            "output_payload": latest_run.output_payload if latest_run else {},
            "vision_analysis_id": selected_image.id if selected_image else (latest_run.vision_analysis_id if latest_run else None),
            "analysis_session_id": (selected_image.analysis_session_id if selected_image else (latest_run.analysis_session_id if latest_run else None)),
        },
        "current_project": {
            "id": project_obj.id,
            "name": project_obj.name,
            "location": project_obj.location,
        } if project_obj else None,
        "selected_image": selected_image_payload,
        "latest_image": selected_image_payload,
        "available_images": [
            {
                "id": va.id,
                "image_uid": va.image_uid or f"IMG-{va.id:05d}",
                "analysis_session_id": va.analysis_session_id or f"SESSION-{va.id:05d}",
                "project_id": va.project_id,
                "zone": va.zone or "General Site",
                "orchestration_status": va.orchestration_status,
                "uploaded_at": to_utc_iso(va.uploaded_at or va.created_at),
            }
            for va in available_images_rows
        ],
        "findings": [AgentFindingOut.model_validate(f) for f in findings],
        "associated_events": [
            {
                "id": e.id,
                "project_id": e.project_id,
                "worker_id": e.worker_id,
                "zone": e.zone,
                "violation_category": e.violation_category,
                "risk_level": e.risk_level,
                "event_status": e.event_status,
                "repeat_count": e.repeat_count or 1,
                "timestamp": to_utc_iso(e.timestamp),
                "vision_analysis_id": e.vision_analysis_id,
                "analysis_session_id": e.analysis_session_id,
            }
            for e in events
        ],
        "execution_history": [AgentRunExtendedOut.model_validate(r) for r in runs],
        "domain_data": domain_data,
    }


@router.post("/api/agents/{agent_name}/run/{project_id}")
def run_individual_agent_endpoint(
    agent_name: str,
    project_id: int,
    vision_analysis_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if agent_name not in AGENT_RUNNERS:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found.")
    verify_project_access(db, current_user, project_id, require_write=True)

    res = execute_agent_with_tracking(
        db=db,
        agent_name=agent_name,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        runner_fn=AGENT_RUNNERS[agent_name]
    )
    return {
        "agent_run": AgentRunExtendedOut.model_validate(res["agent_run"]),
        "status": res["status"],
        "output": res["output"],
        "error": res["error"],
    }


@router.post("/api/agents/{agent_name}/retry/{project_id}")
def retry_individual_agent_endpoint(
    agent_name: str,
    project_id: int,
    vision_analysis_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if agent_name not in AGENT_RUNNERS:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found.")
    verify_project_access(db, current_user, project_id, require_write=True)

    res = retry_single_agent(
        db=db,
        agent_name=agent_name,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id
    )
    return {
        "agent_run": AgentRunExtendedOut.model_validate(res["agent_run"]),
        "status": res["status"],
        "output": res["output"],
        "error": res["error"],
    }


@router.post("/api/agents/orchestrate/{project_id}")
def trigger_central_orchestrator(
    project_id: int,
    vision_analysis_id: Optional[int] = Query(None),
    simulate_failure_agent: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=True)
    res = run_central_orchestration(
        db=db,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        simulate_failure_agent=simulate_failure_agent
    )
    return {
        "parent_run_id": res.get("parent_run_id"),
        "vision_analysis_id": res.get("vision_analysis_id"),
        "overall_status": res.get("overall_status"),
        "unified_risk_score": res.get("unified_risk_score"),
        "completed_agents": res.get("completed_agents", []),
        "failed_agents": res.get("failed_agents", []),
        "summary": res.get("summary"),
        "agent_results": {
            k: {
                "run_id": v.get("run_id"),
                "status": v.get("status"),
                "duration_ms": v.get("duration_ms"),
                "summary": v.get("summary"),
                "error": v.get("error"),
            }
            for k, v in (res.get("agent_results") or {}).items()
        },
    }


# ---------------------------------------------------------
# COMPLIANCE, INSURANCE & CORRECTIVE ACTIONS ENDPOINTS
# ---------------------------------------------------------

@router.get("/api/compliance", response_model=List[ComplianceAssessmentOut])
def list_compliance_assessments(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(ComplianceAssessment)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        q = q.filter(ComplianceAssessment.project_id == project_id)
    else:
        ids = get_accessible_project_ids(db, current_user)
        if ids is not None:
            if not ids:
                return []
            q = q.filter(ComplianceAssessment.project_id.in_(ids))
    if vision_analysis_id is not None:
        q = q.filter(ComplianceAssessment.vision_analysis_id == vision_analysis_id)
    if analysis_session_id:
        q = q.filter(ComplianceAssessment.analysis_session_id == analysis_session_id)
    if status_filter:
        q = q.filter(ComplianceAssessment.status == status_filter)
    return q.order_by(ComplianceAssessment.created_at.desc()).limit(100).all()


@router.get("/api/insurance", response_model=List[InsuranceAssessmentOut])
def list_insurance_assessments(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(InsuranceAssessment)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        q = q.filter(InsuranceAssessment.project_id == project_id)
    else:
        ids = get_accessible_project_ids(db, current_user)
        if ids is not None:
            if not ids:
                return []
            q = q.filter(InsuranceAssessment.project_id.in_(ids))
    if vision_analysis_id is not None:
        q = q.filter(InsuranceAssessment.vision_analysis_id == vision_analysis_id)
    if analysis_session_id:
        q = q.filter(InsuranceAssessment.analysis_session_id == analysis_session_id)
    return q.order_by(InsuranceAssessment.created_at.desc()).limit(100).all()


@router.get("/api/recommendations", response_model=List[RecommendationOut])
def list_recommendations(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(Recommendation)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        q = q.filter(Recommendation.project_id == project_id)
    else:
        ids = get_accessible_project_ids(db, current_user)
        if ids is not None:
            if not ids:
                return []
            q = q.filter(Recommendation.project_id.in_(ids))
    if vision_analysis_id is not None:
        q = q.filter(Recommendation.vision_analysis_id == vision_analysis_id)
    if analysis_session_id:
        q = q.filter(Recommendation.analysis_session_id == analysis_session_id)
    return q.order_by(Recommendation.created_at.desc()).limit(100).all()


@router.get("/api/corrective-actions", response_model=List[CorrectiveActionOut])
def list_corrective_actions(
    project_id: Optional[int] = Query(None),
    vision_analysis_id: Optional[int] = Query(None),
    analysis_session_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(CorrectiveAction)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        q = q.filter(CorrectiveAction.project_id == project_id)
    else:
        ids = get_accessible_project_ids(db, current_user)
        if ids is not None:
            if not ids:
                return []
            q = q.filter(CorrectiveAction.project_id.in_(ids))
    if vision_analysis_id is not None:
        q = q.filter(CorrectiveAction.vision_analysis_id == vision_analysis_id)
    if analysis_session_id:
        q = q.filter(CorrectiveAction.analysis_session_id == analysis_session_id)
    return q.order_by(CorrectiveAction.created_at.desc()).limit(100).all()


@router.patch("/api/corrective-actions/{action_id}", response_model=CorrectiveActionOut)
def update_corrective_action(
    action_id: int,
    payload: CorrectiveActionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    action = db.query(CorrectiveAction).filter(CorrectiveAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=404, detail="Corrective action not found.")
    verify_project_access(db, current_user, action.project_id, require_write=True)

    action.status = payload.status
    if payload.status == "Verified":
        action.verified_by = current_user.name
        action.verified_at = datetime.utcnow()
        if action.recommendation:
            action.recommendation.status = "Completed"
    elif payload.status == "In Progress" and action.recommendation:
        action.recommendation.status = "In Progress"

    db.commit()
    db.refresh(action)
    return action
