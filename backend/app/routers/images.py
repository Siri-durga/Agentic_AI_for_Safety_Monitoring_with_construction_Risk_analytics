import uuid
import hashlib
from typing import List
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SiteImage, Hazard, Incident, User
from app.schemas import SiteImageOut, ImageUploadResponse, HazardOut, IncidentOut
from app.config import settings
from app.services.vision import analyze_image_file, classify_detections
from app.deps import get_current_user, verify_project_access

router = APIRouter(prefix="/api/projects", tags=["images"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.get("/{project_id}/images", response_model=List[SiteImageOut])
def get_project_images(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=False)
    return db.query(SiteImage).filter(
        SiteImage.project_id == project_id
    ).order_by(SiteImage.created_at.desc()).all()


@router.post("/{project_id}/images", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_project_image(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=True)

    file_ext = Path(file.filename or "").suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS or file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Allowed formats are JPG and PNG."
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum permitted limit of 10 MB."
        )
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    image_hash = hashlib.sha256(content).hexdigest()
    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    dest_path = settings.upload_path / unique_filename
    with open(dest_path, "wb") as f:
        f.write(content)

    detections, annotated_path, note = analyze_image_file(dest_path)

    web_file_path = f"/uploads/{unique_filename}"
    web_annotated_path = f"/uploads/{annotated_path.name}" if annotated_path else None

    site_image = SiteImage(
        project_id=project_id,
        file_path=web_file_path,
        annotated_file_path=web_annotated_path,
        image_hash=image_hash,
        detections=detections
    )
    db.add(site_image)
    db.flush()

    open_hazards = db.query(Hazard).filter(
        Hazard.project_id == project_id,
        Hazard.status == "Open"
    ).all()
    existing_titles = {h.title for h in open_hazards}

    hazard_candidates, incident_candidates = classify_detections(detections, project_id, existing_titles)

    created_hazards = []
    for hc in hazard_candidates:
        h = Hazard(
            project_id=project_id,
            title=hc["title"],
            category=hc["category"],
            severity=hc["severity"],
            likelihood=hc["likelihood"],
            hazard_score=hc["hazard_score"],
            source="vision",
            description=hc.get("description") or "Detected from uploaded site image.",
            status="Open",
            recommendation=hc.get("recommendation")
        )
        db.add(h)
        created_hazards.append(h)

    created_incidents = []
    for ic in incident_candidates:
        inc = Incident(
            project_id=project_id,
            title=ic["title"],
            incident_type=ic["incident_type"],
            severity=ic["severity"],
            status="Open"
        )
        db.add(inc)
        created_incidents.append(inc)

    db.commit()
    db.refresh(site_image)
    for h in created_hazards:
        db.refresh(h)
    for inc in created_incidents:
        db.refresh(inc)

    return ImageUploadResponse(
        image=SiteImageOut.model_validate(site_image),
        hazards_created=[HazardOut.model_validate(h) for h in created_hazards],
        incidents_created=[IncidentOut.model_validate(inc) for inc in created_incidents],
        note=note
    )
