from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models import OshaBenchmark

def get_osha_benchmarks(db: Session) -> List[OshaBenchmark]:
    """Retrieve all OSHA industry benchmarks sorted by share percentage descending."""
    return db.query(OshaBenchmark).order_by(OshaBenchmark.share_pct.desc()).all()

def get_top_n_osha_categories(db: Session, n: int = 3) -> List[str]:
    """Returns top N OSHA categories by citation share."""
    benchmarks = get_osha_benchmarks(db)
    return [b.category for b in benchmarks[:n]]

def get_osha_data_status(db: Session) -> str:
    """Returns 'full', 'sample', or 'missing' depending on stored OSHA data."""
    count = db.query(OshaBenchmark).count()
    if count == 0:
        return "missing"
    sample_record = db.query(OshaBenchmark).first()
    if sample_record and "sample" in (sample_record.source_note or "").lower():
        return "sample"
    return "full"
