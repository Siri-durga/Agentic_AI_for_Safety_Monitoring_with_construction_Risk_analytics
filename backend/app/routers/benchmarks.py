from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import OshaBenchmark, User
from app.schemas import OshaBenchmarkOut
from app.deps import get_current_user

router = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"])

@router.get("/osha", response_model=List[OshaBenchmarkOut])
def get_osha_benchmarks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return db.query(OshaBenchmark).order_by(OshaBenchmark.share_pct.desc()).all()
