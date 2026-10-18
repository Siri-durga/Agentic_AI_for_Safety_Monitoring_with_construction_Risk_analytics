from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentRun, Project, Hazard, Alert, User
from app.schemas import AgentRunOut, AgentRunResponse, AgentNodeStep, HazardOut, AlertOut
from app.agents.site_risk_agent import run_site_risk_agent
from app.deps import get_current_user

router = APIRouter(prefix="/api/agent", tags=["agent"])

@router.get("/runs", response_model=List[AgentRunOut])
def get_agent_runs(
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(AgentRun)
    if project_id is not None:
        query = query.filter(AgentRun.project_id == project_id)
    return query.order_by(AgentRun.started_at.desc()).all()

@router.post("/run/{project_id}", response_model=AgentRunResponse)
def trigger_site_risk_agent(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    final_state = run_site_risk_agent(project_id, db)
    run_id = final_state.get("run_id")

    agent_run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not agent_run:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Agent run failed to persist.")

    steps = [
        AgentNodeStep(
            node=s["node"],
            status=s["status"],
            message=s["message"],
            timestamp=datetime.fromisoformat(s["timestamp"])
        )
        for s in final_state.get("steps", [])
    ]

    # Convert new hazards and alerts to Pydantic models
    new_hazards_list = [HazardOut.model_validate(h) for h in db.query(Hazard).filter(
        Hazard.project_id == project_id,
        Hazard.source == "agent"
    ).order_by(Hazard.created_at.desc()).limit(len(final_state.get("new_hazards", []))).all()]

    new_alerts_list = [AlertOut.model_validate(a) for a in db.query(Alert).filter(
        Alert.project_id == project_id
    ).order_by(Alert.created_at.desc()).limit(len(final_state.get("new_alerts", []))).all()]

    return AgentRunResponse(
        agent_run=AgentRunOut.model_validate(agent_run),
        new_hazards=new_hazards_list,
        new_alerts=new_alerts_list,
        steps=steps
    )
