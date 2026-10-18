from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import HealthCheckResponse
from app.config import settings
from app.services.vision import get_vision_health_status
from app.services.benchmarks import get_osha_data_status

router = APIRouter(prefix="/api/health", tags=["health"])

@router.get("", response_model=HealthCheckResponse)
def get_health_status(db: Session = Depends(get_db)):
    ppe_status, fallback_status = get_vision_health_status()
    osha_status = get_osha_data_status(db)

    llm_provider = settings.LLM_PROVIDER
    if llm_provider == "anthropic" and not settings.ANTHROPIC_API_KEY:
        llm_provider = "template_fallback"
    elif llm_provider == "openai" and not settings.OPENAI_API_KEY:
        llm_provider = "template_fallback"

    return HealthCheckResponse(
        status="ok",
        ppe_model=ppe_status,
        fallback_model=fallback_status,
        llm_provider=llm_provider,
        osha_data=osha_status
    )
