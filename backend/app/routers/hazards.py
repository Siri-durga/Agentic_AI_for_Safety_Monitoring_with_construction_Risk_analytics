from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Hazard, User
from app.schemas import HazardCreate, HazardUpdate, HazardOut, HAZARD_CATEGORIES
from app.services.scoring import calculate_hazard_score
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access

router = APIRouter(prefix="/api/hazards", tags=["hazards"])


@router.get("", response_model=List[HazardOut])
def get_hazards(
    project_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Hazard)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(Hazard.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(Hazard.project_id.in_(accessible_ids))

    if status_filter:
        query = query.filter(Hazard.status == status_filter)
    if category:
        query = query.filter(Hazard.category == category)
    return query.order_by(Hazard.created_at.desc()).all()


@router.post("", response_model=HazardOut, status_code=status.HTTP_201_CREATED)
def create_hazard(
    hazard_in: HazardCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, hazard_in.project_id, require_write=True)

    if hazard_in.category not in HAZARD_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid category. Must be one of: {', '.join(HAZARD_CATEGORIES)}"
        )

    score = calculate_hazard_score(hazard_in.severity, hazard_in.likelihood)
    hazard = Hazard(
        project_id=hazard_in.project_id,
        title=hazard_in.title,
        category=hazard_in.category,
        severity=hazard_in.severity,
        likelihood=hazard_in.likelihood,
        status=hazard_in.status or "Open",
        description=hazard_in.description,
        source=hazard_in.source or "manual",
        hazard_score=score,
        recommendation=hazard_in.recommendation
    )
    db.add(hazard)
    db.commit()
    db.refresh(hazard)
    return hazard


@router.get("/{hazard_id}", response_model=HazardOut)
def get_hazard(
    hazard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    hazard = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hazard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hazard not found.")
    verify_project_access(db, current_user, hazard.project_id, require_write=False)
    return hazard


@router.patch("/{hazard_id}", response_model=HazardOut)
def update_hazard(
    hazard_id: int,
    hazard_in: HazardUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    hazard = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hazard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hazard not found.")
    verify_project_access(db, current_user, hazard.project_id, require_write=True)

    if hazard_in.status is not None:
        hazard.status = hazard_in.status
    if hazard_in.severity is not None:
        hazard.severity = hazard_in.severity
    if hazard_in.likelihood is not None:
        hazard.likelihood = hazard_in.likelihood
    if hazard_in.recommendation is not None:
        hazard.recommendation = hazard_in.recommendation
    if hazard_in.description is not None:
        hazard.description = hazard_in.description

    hazard.hazard_score = calculate_hazard_score(hazard.severity, hazard.likelihood)
    db.commit()
    db.refresh(hazard)
    return hazard


@router.delete("/{hazard_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_hazard(
    hazard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    hazard = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not hazard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hazard not found.")
    verify_project_access(db, current_user, hazard.project_id, require_write=True)
    db.delete(hazard)
    db.commit()
    return None
