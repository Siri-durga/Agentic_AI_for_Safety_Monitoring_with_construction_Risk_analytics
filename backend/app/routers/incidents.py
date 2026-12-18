from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Incident, User
from app.schemas import IncidentCreate, IncidentUpdate, IncidentOut
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.get("", response_model=List[IncidentOut])
def get_incidents(
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Incident)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(Incident.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(Incident.project_id.in_(accessible_ids))
    return query.order_by(Incident.created_at.desc()).all()


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    incident_in: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, incident_in.project_id, require_write=True)

    incident = Incident(
        project_id=incident_in.project_id,
        title=incident_in.title,
        incident_type=incident_in.incident_type,
        severity=incident_in.severity,
        status=incident_in.status or "Open"
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: int,
    incident_in: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    verify_project_access(db, current_user, incident.project_id, require_write=True)

    if incident_in.status is not None:
        incident.status = incident_in.status
    if incident_in.severity is not None:
        incident.severity = incident_in.severity

    db.commit()
    db.refresh(incident)
    return incident
