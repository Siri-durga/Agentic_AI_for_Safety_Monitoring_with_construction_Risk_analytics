from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SiteObservation, Hazard, User
from app.schemas import SiteObservationCreate, SiteObservationOut
from app.services.rules import evaluate_observation_rules
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access

router = APIRouter(prefix="/api/observations", tags=["observations"])


@router.get("", response_model=List[SiteObservationOut])
def get_observations(
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(SiteObservation)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(SiteObservation.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(SiteObservation.project_id.in_(accessible_ids))
    return query.order_by(SiteObservation.observed_at.desc()).all()


@router.post("", response_model=SiteObservationOut, status_code=status.HTTP_201_CREATED)
def create_observation(
    obs_in: SiteObservationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, obs_in.project_id, require_write=True)

    obs = SiteObservation(
        project_id=obs_in.project_id,
        observed_at=obs_in.observed_at or datetime.utcnow(),
        weather=obs_in.weather,
        wind_speed_kmh=obs_in.wind_speed_kmh,
        temperature_c=obs_in.temperature_c,
        workers_on_site=obs_in.workers_on_site,
        equipment_inspection_overdue_count=obs_in.equipment_inspection_overdue_count,
        scaffold_inspection_status=obs_in.scaffold_inspection_status,
        notes=obs_in.notes
    )
    db.add(obs)
    db.flush()

    open_hazards = db.query(Hazard).filter(
        Hazard.project_id == obs_in.project_id,
        Hazard.status == "Open"
    ).all()
    existing_titles = {h.title for h in open_hazards}

    candidates = evaluate_observation_rules(obs, existing_titles)
    for c in candidates:
        new_h = Hazard(
            project_id=c["project_id"],
            title=c["title"],
            category=c["category"],
            severity=c["severity"],
            likelihood=c["likelihood"],
            hazard_score=c["hazard_score"],
            source=c["source"],
            description=c["description"],
            status=c["status"],
            recommendation=c["recommendation"]
        )
        db.add(new_h)

    db.commit()
    db.refresh(obs)
    return obs
