from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import GeneratedReport, SafetyEvent, VisionAnalysis, AgentRun, User
from app.schemas import GeneratedReportOut, to_utc_iso
from app.agents.base import AGENT_REGISTRY
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access
from app.services.pdf_report import generate_event_insurance_pdf, generate_project_risk_pdf

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/event/{event_id}/readiness")
def check_event_report_readiness(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Checks whether all agents on an event's originating image have finished executing."""
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Safety event '{event_id}' not found.")
    verify_project_access(db, current_user, event.project_id, require_write=False)

    analysis = None
    if event.vision_analysis_id:
        analysis = db.query(VisionAnalysis).filter(VisionAnalysis.id == event.vision_analysis_id).first()

    runs = []
    if analysis:
        runs = db.query(AgentRun).filter(
            AgentRun.vision_analysis_id == analysis.id,
            AgentRun.agent_name != "central_orchestrator"
        ).order_by(AgentRun.started_at.desc()).all()

    latest = {}
    for r in runs:
        if r.agent_name not in latest:
            latest[r.agent_name] = r

    completed = [k for k in AGENT_REGISTRY if k in latest and latest[k].status == "completed"]
    running = [k for k in AGENT_REGISTRY if k in latest and latest[k].status in ("running", "queued")]
    failed = [k for k in AGENT_REGISTRY if k in latest and latest[k].status == "failed"]
    missing = [k for k in AGENT_REGISTRY if k not in latest]

    return {
        "event_id": event.id,
        "vision_analysis_id": analysis.id if analysis else None,
        "image_uid": (analysis.image_uid or f"IMG-{analysis.id:05d}") if analysis else None,
        "analysis_session_id": (analysis.analysis_session_id or event.analysis_session_id) if analysis else event.analysis_session_id,
        "is_ready": len(running) == 0,
        "completed_agents": completed,
        "running_agents": running,
        "failed_agents": failed,
        "missing_agents": missing,
        "uploaded_at": to_utc_iso(analysis.uploaded_at or analysis.created_at) if analysis else to_utc_iso(event.timestamp),
        "analysis_started_at": to_utc_iso(analysis.analysis_started_at) if analysis else None,
        "analysis_completed_at": to_utc_iso(analysis.analysis_completed_at) if analysis else None,
    }


@router.get("", response_model=List[GeneratedReportOut])
def list_generated_reports(
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    q = db.query(GeneratedReport)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        q = q.filter(GeneratedReport.project_id == project_id)
    else:
        ids = get_accessible_project_ids(db, current_user)
        if ids is not None:
            if not ids:
                return []
            q = q.filter(GeneratedReport.project_id.in_(ids))
    return q.order_by(GeneratedReport.created_at.desc()).limit(50).all()


@router.post("/event/{event_id}", response_model=GeneratedReportOut, status_code=status.HTTP_201_CREATED)
def create_event_report(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Safety event '{event_id}' not found.")
    verify_project_access(db, current_user, event.project_id, require_write=False)
    return generate_event_insurance_pdf(db, event_id=event_id, generated_by_user_id=current_user.id)


@router.get("/event/{event_id}/download")
def download_event_insurance_report(
    event_id: str,
    regenerate: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    event = db.query(SafetyEvent).filter(SafetyEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Safety event '{event_id}' not found.")
    verify_project_access(db, current_user, event.project_id, require_write=False)

    report = None
    if not regenerate:
        report = db.query(GeneratedReport).filter(
            GeneratedReport.safety_event_id == event_id
        ).order_by(GeneratedReport.created_at.desc()).first()

    if not report or not Path(report.file_path).is_file():
        report = generate_event_insurance_pdf(db, event_id=event_id, generated_by_user_id=current_user.id)

    pdf_path = Path(report.file_path)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"BuildSure_Insurance_Risk_Report_{event_id}_{report.report_uid}.pdf"
    )


@router.post("/project/{project_id}", response_model=GeneratedReportOut, status_code=status.HTTP_201_CREATED)
def create_project_report(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=False)
    return generate_project_risk_pdf(db, project_id=project_id, generated_by_user_id=current_user.id)


@router.get("/project/{project_id}/download")
def download_project_risk_report(
    project_id: int,
    regenerate: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=False)

    report = None
    if not regenerate:
        report = db.query(GeneratedReport).filter(
            GeneratedReport.project_id == project_id,
            GeneratedReport.report_type == "project_risk"
        ).order_by(GeneratedReport.created_at.desc()).first()

    if not report or not Path(report.file_path).is_file():
        report = generate_project_risk_pdf(db, project_id=project_id, generated_by_user_id=current_user.id)

    pdf_path = Path(report.file_path)
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=f"BuildSure_Project_{project_id}_Risk_Report_{report.report_uid}.pdf"
    )


@router.get("/{report_uid}/download")
def download_report_by_uid(
    report_uid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    report = db.query(GeneratedReport).filter(GeneratedReport.report_uid == report_uid).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    verify_project_access(db, current_user, report.project_id, require_write=False)
    pdf_path = Path(report.file_path)
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="PDF file not found on disk.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name
    )
