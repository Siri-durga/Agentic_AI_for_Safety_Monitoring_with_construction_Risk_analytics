import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from sqlalchemy.orm import Session

from app.models import AgentRun, AgentFinding, VisionAnalysis, Project

logger = logging.getLogger("agents")

AGENT_REGISTRY = {
    "site_monitoring": {
        "display_name": "Site Monitoring Agent",
        "description": "Analyzes site imagery, objects, workers, vehicles, configured zones, and environmental observations.",
        "route": "/app/agents/site_monitoring",
    },
    "risk_assessment": {
        "display_name": "Risk Assessment Agent",
        "description": "Evaluates severity & likelihood, computes hazard & project risk scores, and explains risk bands.",
        "route": "/app/agents/risk_assessment",
    },
    "safety_compliance": {
        "display_name": "Safety Compliance Agent",
        "description": "Checks assessable safety requirements against US OSHA & India BOCW/IS standards with evidence trails.",
        "route": "/app/agents/safety_compliance",
    },
    "insurance_risk": {
        "display_name": "Insurance Risk Agent",
        "description": "Identifies loss exposure indicators across injury, equipment, property, and operational interruption.",
        "route": "/app/agents/insurance_risk",
    },
    "worker_safety": {
        "display_name": "Worker Safety Agent",
        "description": "Tracks anonymized worker PPE compliance trends, repeat infractions, and targeted training needs.",
        "route": "/app/agents/worker_safety",
    },
    "incident_intelligence": {
        "display_name": "Incident Intelligence Agent",
        "description": "Consolidates detections into deduplicated safety events, manages lifecycle, and detects recurring patterns.",
        "route": "/app/agents/incident_intelligence",
    },
    "recommendation": {
        "display_name": "Recommendation Agent",
        "description": "Synthesizes cross-agent intelligence into prioritized, role-assigned corrective actions.",
        "route": "/app/agents/recommendation",
    },
}


def execute_agent_with_tracking(
    db: Session,
    agent_name: str,
    project_id: int,
    vision_analysis_id: Optional[int],
    runner_fn: Callable[[Session, int, Optional[int], int], Dict[str, Any]],
    parent_run_id: Optional[int] = None,
    retry_count: int = 0
) -> Dict[str, Any]:
    """
    Executes an individual agent safely with timing, DB run tracking, and partial-failure isolation.
    Returns: {"agent_run": AgentRun, "status": "completed"|"failed", "output": dict, "error": Optional[str]}
    """
    from app.models import AnalysisSession

    started_at = datetime.utcnow()
    t0 = time.perf_counter()

    analysis_session_id = None
    if vision_analysis_id is not None:
        va = db.query(VisionAnalysis).filter(
            VisionAnalysis.id == vision_analysis_id,
            VisionAnalysis.project_id == project_id
        ).first()
        if not va:
            raise ValueError(f"VisionAnalysis #{vision_analysis_id} does not belong to Project #{project_id}.")
        analysis_session_id = va.analysis_session_id

    run = AgentRun(
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        analysis_session_id=analysis_session_id,
        agent_name=agent_name,
        parent_run_id=parent_run_id,
        started_at=started_at,
        status="running",
        risk_score=0,
        hazards_found=0,
        retry_count=retry_count
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        output = runner_fn(db, project_id, vision_analysis_id, run.id)
        duration_ms = int((time.perf_counter() - t0) * 1000)

        run.finished_at = datetime.utcnow()
        run.duration_ms = duration_ms
        run.status = "completed"
        run.summary = output.get("summary", f"{agent_name} completed.")
        run.risk_score = int(output.get("risk_score", 0) or 0)
        run.hazards_found = int(output.get("findings_count", output.get("hazards_found", 0)) or 0)
        run.output_payload = output
        run.error_message = None
        db.commit()
        db.refresh(run)

        return {
            "agent_run": run,
            "status": "completed",
            "output": output,
            "error": None,
        }
    except Exception as exc:
        db.rollback()
        duration_ms = int((time.perf_counter() - t0) * 1000)
        logger.exception(f"[{agent_name}] Execution failed: {exc}")

        # Reload run in clean transaction to record failure status
        failed_run = db.query(AgentRun).filter(AgentRun.id == run.id).first()
        if failed_run:
            failed_run.finished_at = datetime.utcnow()
            failed_run.duration_ms = duration_ms
            failed_run.status = "failed"
            failed_run.error_message = str(exc)
            failed_run.summary = f"{agent_name} failed: {str(exc)[:200]}"
            db.commit()
            db.refresh(failed_run)
            run = failed_run

        return {
            "agent_run": run,
            "status": "failed",
            "output": {},
            "error": str(exc),
        }


def save_agent_finding(
    db: Session,
    agent_run_id: int,
    agent_name: str,
    project_id: int,
    vision_analysis_id: Optional[int],
    finding_type: str,
    title: str,
    summary: str,
    severity: str = "Medium",
    confidence: Optional[float] = None,
    bbox: Optional[List[float]] = None,
    safety_event_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    analysis_session_id: Optional[str] = None
) -> AgentFinding:
    if analysis_session_id is None and vision_analysis_id is not None:
        va = db.query(VisionAnalysis).filter(VisionAnalysis.id == vision_analysis_id).first()
        if va:
            analysis_session_id = va.analysis_session_id

    finding = AgentFinding(
        agent_run_id=agent_run_id,
        agent_name=agent_name,
        project_id=project_id,
        vision_analysis_id=vision_analysis_id,
        analysis_session_id=analysis_session_id,
        safety_event_id=safety_event_id,
        finding_type=finding_type,
        title=title,
        severity=severity,
        confidence=confidence,
        bbox=bbox,
        summary=summary,
        details=details or {}
    )
    db.add(finding)
    return finding


def get_latest_vision_analysis(
    db: Session,
    project_id: int,
    vision_analysis_id: Optional[int] = None,
    analysis_session_id: Optional[str] = None
) -> Optional[VisionAnalysis]:
    """
    Strictly resolves the target VisionAnalysis scoped to project_id.
    Never returns an image belonging to a different project.
    """
    if vision_analysis_id is not None:
        va = db.query(VisionAnalysis).filter(
            VisionAnalysis.id == vision_analysis_id,
            VisionAnalysis.project_id == project_id
        ).first()
        if not va:
            raise ValueError(f"VisionAnalysis #{vision_analysis_id} not found for Project #{project_id}.")
        return va
    if analysis_session_id:
        va = db.query(VisionAnalysis).filter(
            VisionAnalysis.analysis_session_id == analysis_session_id,
            VisionAnalysis.project_id == project_id
        ).first()
        if not va:
            raise ValueError(f"AnalysisSession '{analysis_session_id}' not found for Project #{project_id}.")
        return va
    return None
