from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Project, Hazard, User
from app.schemas import ProjectCreate, ProjectUpdate, ProjectOut, ProjectWithScore
from app.services.scoring import calculate_project_risk_score
from app.deps import get_current_user

router = APIRouter(prefix="/api/projects", tags=["projects"])

def enrich_project_with_score(project: Project) -> ProjectWithScore:
    score_data = calculate_project_risk_score(project.hazards)
    return ProjectWithScore(
        id=project.id,
        name=project.name,
        location=project.location,
        status=project.status,
        created_at=project.created_at,
        risk_score=score_data["score"],
        band=score_data["band"],
        open_hazards=score_data["open_hazards"],
        top_category=score_data["top_category"]
    )

@router.get("", response_model=List[ProjectWithScore])
def get_projects(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    return [enrich_project_with_score(p) for p in projects]

@router.post("", response_model=ProjectWithScore, status_code=status.HTTP_201_CREATED)
def create_project(project_in: ProjectCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    project = Project(
        name=project_in.name,
        location=project_in.location,
        status=project_in.status or "Active"
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return enrich_project_with_score(project)

@router.get("/{project_id}", response_model=ProjectWithScore)
def get_project(project_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return enrich_project_with_score(project)

@router.patch("/{project_id}", response_model=ProjectWithScore)
def update_project(project_id: int, project_in: ProjectUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    if project_in.name is not None:
        project.name = project_in.name
    if project_in.location is not None:
        project.location = project_in.location
    if project_in.status is not None:
        project.status = project_in.status

    db.commit()
    db.refresh(project)
    return enrich_project_with_score(project)

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    db.delete(project)
    db.commit()
    return None
