import shutil
from typing import List, Optional
from pathlib import Path
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import VisionAnalysis, Project, User
from app.deps import get_current_user_optional, get_current_user
from app.schemas import (
    VisionPredictResponse,
    VisionModelInfoResponse,
    VisionAnalysisOut,
    VisionPersonItem,
    HazardOut
)
from app.services.vision import (
    process_image_upload,
    get_vision_model_info,
    BASE_DIR
)

logger = logging.getLogger("vision_router")

router = APIRouter(prefix="/api/vision", tags=["vision"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE = 15 * 1024 * 1024  # 15 MB

@router.get("/model-info", response_model=VisionModelInfoResponse)
def get_model_info():
    """Returns active model details, classes, and training metrics."""
    return get_vision_model_info()

@router.post("/predict", response_model=VisionPredictResponse)
async def predict_image(
    file: UploadFile = File(...),
    project_id: Optional[int] = Form(None),
    create_hazards: Optional[bool] = Form(False),
    conf: Optional[float] = Form(None),
    high_accuracy: Optional[bool] = Form(False),
    mode: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Analyzes an uploaded site photo using Two-Stage YOLO inference or Single-Stage mode.
    Returns detected objects, per-person compliance, risk rating, and optionally creates hazards.
    """
    # 1. Validate file extension and content type
    file_ext = Path(file.filename or "").suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{file_ext}'. Allowed formats are JPG, JPEG, PNG, and WEBP."
        )

    # 2. Read content and validate size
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

    # Validate project exists if project_id provided
    if project_id:
        proj = db.query(Project).filter(Project.id == project_id).first()
        if not proj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with ID {project_id} not found."
            )

    # 3. Execute inference
    try:
        result = await process_image_upload(
            image_bytes=content,
            filename=file.filename or "site_photo.jpg",
            project_id=project_id,
            create_hazards=bool(create_hazards),
            db=db,
            user_conf=conf,
            high_accuracy=bool(high_accuracy),
            mode=mode
        )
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

    # Format created hazards for schema
    hazards_out = []
    if result.get("hazards_created"):
        for h in result["hazards_created"]:
            hazards_out.append(HazardOut.model_validate(h))

    persons_out = []
    if result.get("persons"):
        for p in result["persons"]:
            persons_out.append(VisionPersonItem.model_validate(p))

    return VisionPredictResponse(
        analysis_id=result.get("analysis_id"),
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
        recommendations=result.get("recommendations", []),
        message=result.get("message"),
        risk_score_before=result.get("risk_score_before"),
        risk_score_after=result.get("risk_score_after")
    )

@router.post("/hard-examples")
async def save_hard_example(
    analysis_id: Optional[int] = Form(None),
    file: Optional[UploadFile] = File(None),
    note: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Saves an uploaded photo or past analysis image into ml/hard_examples/
    for future training dataset augmentation.
    """
    hard_examples_dir = BASE_DIR.parent / "ml" / "hard_examples"
    hard_examples_dir.mkdir(parents=True, exist_ok=True)

    dest_filename = None

    if analysis_id is not None:
        record = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
        if not record or not record.original_path:
            raise HTTPException(status_code=404, detail="Analysis record or image file not found.")
        src_path = Path(record.original_path)
        if not src_path.exists():
            raise HTTPException(status_code=404, detail="Source image file missing from server.")
        dest_filename = f"hard_analysis_{analysis_id}_{src_path.name}"
        dest_path = hard_examples_dir / dest_filename
        shutil.copy2(src_path, dest_path)
    elif file is not None:
        content = await file.read()
        dest_filename = f"hard_upload_{file.filename}"
        dest_path = hard_examples_dir / dest_filename
        with open(dest_path, "wb") as f:
            f.write(content)
    else:
        raise HTTPException(status_code=400, detail="Provide either analysis_id or file.")

    if note:
        note_path = hard_examples_dir / f"{Path(dest_filename).stem}.txt"
        with open(note_path, "w", encoding="utf-8") as nf:
            nf.write(note)

    logger.info(f"Saved hard example to: {dest_path}")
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
    db: Session = Depends(get_db)
):
    """Returns the latest 20 vision analysis records."""
    query = db.query(VisionAnalysis)
    if project_id:
        query = query.filter(VisionAnalysis.project_id == project_id)
    return query.order_by(VisionAnalysis.created_at.desc()).limit(limit).all()

@router.get("/{analysis_id}", response_model=VisionAnalysisOut)
def get_vision_analysis(
    analysis_id: int,
    db: Session = Depends(get_db)
):
    """Retrieves a specific vision analysis record by ID."""
    record = db.query(VisionAnalysis).filter(VisionAnalysis.id == analysis_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vision analysis record {analysis_id} not found."
        )
    return record
