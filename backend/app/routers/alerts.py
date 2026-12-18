from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert, User
from app.schemas import AlertOut, AlertAcknowledgeRequest, AlertResolveRequest
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access
from app.services.alert_service import acknowledge_alert, resolve_alert

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=List[AlertOut])
def get_alerts(
    status_filter: Optional[str] = Query(None, alias="status"),
    risk_level: Optional[str] = Query(None),
    zone: Optional[str] = Query(None),
    worker_id: Optional[str] = Query(None),
    violation_category: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Alert)

    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(Alert.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(Alert.project_id.in_(accessible_ids))

    if status_filter and status_filter.lower() != "all":
        query = query.filter(Alert.status == status_filter)
    if risk_level:
        query = query.filter(Alert.risk_level == risk_level)
    if zone:
        query = query.filter(Alert.zone == zone)
    if worker_id:
        query = query.filter(Alert.worker_id == worker_id)
    if violation_category:
        query = query.filter(Alert.violation_category == violation_category)

    return query.order_by(Alert.created_at.desc()).offset(offset).limit(limit).all()


@router.get("/history", response_model=List[AlertOut])
def get_alert_history(
    project_id: Optional[int] = Query(None),
    zone: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Alert)
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
        query = query.filter(Alert.project_id == project_id)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None:
            if not accessible_ids:
                return []
            query = query.filter(Alert.project_id.in_(accessible_ids))
    if zone:
        query = query.filter(Alert.zone == zone)
    return query.order_by(Alert.updated_at.desc()).offset(offset).limit(limit).all()


@router.get("/{alert_id}", response_model=AlertOut)
def get_single_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    if alert.project_id:
        verify_project_access(db, current_user, alert.project_id, require_write=False)
    return alert


@router.patch("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_safety_alert(
    alert_id: int,
    payload: Optional[AlertAcknowledgeRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    if alert.project_id:
        verify_project_access(
            db, current_user, alert.project_id,
            require_write=True,
            allowed_write_roles=["Admin", "Safety Officer", "Project Manager"]
        )
    officer_name = (payload.officer_name if payload and payload.officer_name else None) or current_user.name
    return acknowledge_alert(db, alert_id=alert_id, officer_name=officer_name, actor_user_id=current_user.id)


@router.patch("/{alert_id}/resolve", response_model=AlertOut)
def resolve_safety_alert(
    alert_id: int,
    payload: AlertResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    if alert.project_id:
        verify_project_access(
            db, current_user, alert.project_id,
            require_write=True,
            allowed_write_roles=["Admin", "Safety Officer", "Project Manager"]
        )
    officer_name = payload.officer_name or current_user.name
    return resolve_alert(
        db=db,
        alert_id=alert_id,
        officer_name=officer_name,
        resolution_notes=payload.resolution_notes,
        actor_user_id=current_user.id
    )


@router.patch("/{alert_id}/read", response_model=AlertOut)
def mark_alert_read(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    if alert.project_id:
        verify_project_access(db, current_user, alert.project_id, require_write=True)
    alert.is_read = True
    db.commit()
    db.refresh(alert)
    return alert
