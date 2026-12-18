import shutil
from typing import List, Optional
from pathlib import Path
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import VisionAnalysis, Project, User
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access
from app.schemas import (
    VisionPredictResponse,
    VisionModelInfoResponse,
    VisionAnalysisOut,
    VisionPersonItem,
    HazardOut,
    SafetyEventOut,
    AlertOut
)
from app.config import settings
from app.services.vision import (
    process_image_upload,
    get_vision_model_info,
    BASE_DIR
)

logger = logging.getLogger("vision_router")

router = APIRouter(prefix="/api/vision", tags=["vision"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB


@router.get("/model-info", response_model=VisionModelInfoResponse)
def get_model_info():
    """Returns active model details, classes, and training metrics."""
    return get_vision_model_info()


@router.post("/predict", response_model=VisionPredictResponse)
async def predict_image(
    file: UploadFile = File(...),
    project_id: Optional[int] = Form(None),
    zone: Optional[str] = Form(None),
    create_hazards: Optional[bool] = Form(True),
    run_agents: Optional[bool] = Form(True),
    conf: Optional[float] = Form(None),
    high_accuracy: Optional[bool] = Form(False),
    mode: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Analyzes an uploaded site photo using Two-Stage YOLO inference or Single-Stage mode,
    stores shared image evidence + hash + detections, and triggers the Multi-Agent Orchestrator.
    """
    file_ext = Path(file.filename or "").suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file_ext}'. Allowed formats are JPG, JPEG, PNG, and WEBP."
        )

    try:
        content = await file.read()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read uploaded file: {str(e)}"
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum permitted limit of 15 MB."
        )
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    # Resolve & verify authorized project access
    target_project_id = project_id
    if target_project_id is not None:
        verify_project_access(db, current_user, target_project_id, require_write=True)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is None:
            first_proj = db.query(Project).order_by(Project.id.asc()).first()
            target_project_id = first_proj.id if first_proj else None
        elif accessible_ids:
            target_project_id = accessible_ids[0]
            verify_project_access(db, current_user, target_project_id, require_write=True)

    try:
        result = await process_image_upload(
            image_bytes=content,
            filename=file.filename or "site_photo.jpg",
            project_id=target_project_id,
            create_hazards=bool(create_hazards),
            db=db,
            user_conf=conf,
            high_accuracy=bool(high_accuracy),
            mode=mode,
            zone=zone,
            uploaded_by_user_id=current_user.id
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.exception(f"Unexpected vision inference error: {e}")
        info = get_vision_model_info()
        return VisionPredictResponse(
            analysis_id=None,
            original_url="",
            annotated_url=None,
            model={
                "name": info["model_name"],
                "type": info["model_type"],
                "classes": info["classes"],
                "trained_map50": info.get("trained_map50")
            },
            mode=mode or "two_stage",
            inference_ms=0,
            image_size={"w": 0, "h": 0},
            detections=[],
            persons=[],
            summary={
                "workers_detected": 0,
                "ppe_worn_count": 0,
                "ppe_missing_count": 0,
                "ppe_compliance_pct": None,
                "violations": [],
                "image_risk_level": "Low"
            },
            general_objects=[],
            hazards_created=[],
            recommendations=[],
            message=f"Inference could not be completed: {str(e)}"
        )

    hazards_out = [HazardOut.model_validate(h) for h in (result.get("hazards_created") or [])]

    # Trigger Central Multi-Agent Orchestrator on the uploaded evidence
    analysis_id = result.get("analysis_id")
    orchestration_summary = None
    orchestration_status = "pending"
    safety_events_out = []
    alerts_out = []

    if analysis_id and target_project_id and run_agents:
        try:
            from app.agents.orchestrator import run_central_orchestration
            orch_res = run_central_orchestration(
                db=db,
                project_id=target_project_id,
                vision_analysis_id=analysis_id
            )
            orchestration_status = orch_res.get("overall_status", "completed")
            orchestration_summary = {
                "overall_status": orchestration_status,
                "unified_risk_score": orch_res.get("unified_risk_score", 0),
                "completed_agents": orch_res.get("completed_agents", []),
                "failed_agents": orch_res.get("failed_agents", []),
                "summary": orch_res.get("summary", ""),
                "parent_run_id": orch_res.get("parent_run_id"),
            }
        except Exception as ex:
            logger.exception(f"Central orchestrator error for analysis #{analysis_id}: {ex}")
            orchestration_status = "failed"
    elif analysis_id:
        try:
            from app.services.safety_agent import process_vision_analysis_events
            process_vision_analysis_events(db=db, analysis_id=analysis_id, project_id=target_project_id, zone=zone)
        except Exception as ex:
            logger.warning(f"Could not process vision safety events: {ex}")

    if analysis_id:
        refreshed = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if refreshed:
            safety_events_out = [SafetyEventOut.model_validate(ev) for ev in refreshed.safety_events]
            alerts_out = [AlertOut.model_validate(al) for al in refreshed.alerts]
            orchestration_status = refreshed.orchestration_status

    persons_out = [VisionPersonItem.model_validate(p) for p in (result.get("persons") or [])]

    return VisionPredictResponse(
        analysis_id=analysis_id,
        image_uid=refreshed.image_uid if (analysis_id and refreshed) else result.get("image_uid"),
        analysis_session_id=refreshed.analysis_session_id if (analysis_id and refreshed) else result.get("analysis_session_id"),
        image_hash=result.get("image_hash"),
        image_metadata=result.get("image_metadata"),
        zone=result.get("zone"),
        orchestration_status=orchestration_status,
        uploaded_at=refreshed.uploaded_at if (analysis_id and refreshed) else result.get("uploaded_at"),
        analysis_started_at=refreshed.analysis_started_at if (analysis_id and refreshed) else result.get("analysis_started_at"),
        analysis_completed_at=refreshed.analysis_completed_at if (analysis_id and refreshed) else result.get("analysis_completed_at"),
        original_url=result["original_url"],
        annotated_url=result.get("annotated_url"),
        model=result["model"],
        mode=result.get("mode", "two_stage"),
        inference_ms=result["inference_ms"],
        image_size=result["image_size"],
        detections=result["detections"],
        persons=persons_out,
        summary=result["summary"],
        general_objects=result.get("general_objects", []),
        hazards_created=hazards_out,
        safety_events=safety_events_out,
        alerts=alerts_out,
        recommendations=result.get("recommendations", []),
        message=result.get("message"),
        risk_score_before=result.get("risk_score_before"),
        risk_score_after=result.get("risk_score_after"),
        orchestration_summary=orchestration_summary
    )


@router.post("/hard-examples")
async def save_hard_example(
    analysis_id: Optional[int] = Form(None),
    file: Optional[UploadFile] = File(None),
    note: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    hard_examples_dir = BASE_DIR.parent / "ml" / "hard_examples"
    hard_examples_dir.mkdir(parents=True, exist_ok=True)
    dest_filename = None

    if analysis_id is not None:
        record = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if not record or not record.original_path:
            raise HTTPException(status_code=404, detail="Analysis record or image file not found.")
        if record.project_id:
            verify_project_access(db, current_user, record.project_id, require_write=True)
        src_path = Path(record.original_path)
        if not src_path.is_file():
            filename = Path(record.original_path.replace("\\", "/")).name
            cand = settings.upload_path / filename
            if cand.is_file():
                src_path = cand
            else:
                raise HTTPException(status_code=404, detail="Source image file missing from server.")
        dest_filename = f"hard_analysis_{analysis_id}_{src_path.name}"
        dest_path = hard_examples_dir / dest_filename
        shutil.copy2(src_path, dest_path)
    elif file is not None:
        content = await file.read()
        safe_name = Path(file.filename or "upload.jpg").name
        dest_filename = f"hard_upload_{safe_name}"
        dest_path = hard_examples_dir / dest_filename
        with open(dest_path, "wb") as f:
            f.write(content)
    else:
        raise HTTPException(status_code=400, detail="Provide either analysis_id or file.")

    if note:
        note_path = hard_examples_dir / f"{Path(dest_filename).stem}.txt"
        with open(note_path, "w", encoding="utf-8") as nf:
            nf.write(note)

    return {
        "status": "saved",
        "filename": dest_filename,
        "path": str(dest_path),
        "message": "Image bookmarked in ml/hard_examples/ for retraining."
    }


@router.get("/history", response_model=List[VisionAnalysisOut])
def get_vision_history(
    limit: int = 20,
    project_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(VisionAnalysis)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(VisionAnalysis.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(VisionAnalysis.project_id.in_(accessible_ids))
    return query.order_by(VisionAnalysis.created_at.desc()).limit(limit).all()


@router.get("/{analysis_id}", response_model=VisionAnalysisOut)
def get_vision_analysis(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    record = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vision analysis record {analysis_id} not found."
        )
    if record.project_id:
        verify_project_access(db, current_user, record.project_id, require_write=False)
    if not record.safety_events and record.detections:
        from app.services.safety_agent import process_vision_analysis_events
        process_vision_analysis_events(db, record.id)
        db.refresh(record)
    return record
