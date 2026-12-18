from typing import Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.deps import get_current_user, get_accessible_project_ids, verify_project_access
from app.services.safety_analytics import compute_worker_safety_analytics

router = APIRouter(prefix="/api/safety-analytics", tags=["safety-analytics"])


@router.get("")
def get_safety_analytics(
    project_id: Optional[int] = Query(None),
    zone: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    violation_category: Optional[str] = Query(None),
    worker_id: Optional[str] = Query(None),
    alert_status: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None and len(accessible_ids) == 1:
            project_id = accessible_ids[0]
        elif accessible_ids is not None and len(accessible_ids) == 0:
            return compute_worker_safety_analytics(db=db, project_id=-1)

    return compute_worker_safety_analytics(
        db=db,
        project_id=project_id,
        zone=zone,
        risk_level=risk_level,
        violation_category=violation_category,
        worker_id=worker_id,
        alert_status=alert_status,
        start_date=start_date,
        end_date=end_date
    )


@router.get("/no-alerts")
def get_no_alert_events(
    project_id: Optional[int] = Query(None),
    zone: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if project_id is not None:
        verify_project_access(db, current_user, project_id, require_write=False)
    else:
        accessible_ids = get_accessible_project_ids(db, current_user)
        if accessible_ids is not None and len(accessible_ids) == 1:
            project_id = accessible_ids[0]
        elif accessible_ids is not None and len(accessible_ids) == 0:
            return {"no_alert_events": []}

    analytics = compute_worker_safety_analytics(
        db=db,
        project_id=project_id,
        zone=zone,
        risk_level=risk_level
    )
    return {"no_alert_events": analytics["no_alert_events"][:limit]}
