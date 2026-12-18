from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, ProjectMember, User
from app.schemas import (
    ProjectCreate, ProjectUpdate, ProjectWithScore,
    ProjectMemberCreate, ProjectMemberOut
)
from app.services.scoring import calculate_project_risk_score
from app.deps import (
    get_current_user, get_accessible_project_ids, verify_project_access, normalize_role
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


def enrich_project_with_score(project: Project) -> ProjectWithScore:
    score_data = calculate_project_risk_score(project.hazards)
    return ProjectWithScore(
        id=project.id,
        name=project.name,
        location=project.location,
        status=project.status,
        owner_id=project.owner_id,
        zones=project.zones or [],
        created_at=project.created_at,
        risk_score=score_data["score"],
        band=score_data["band"],
        open_hazards=score_data["open_hazards"],
        top_category=score_data["top_category"]
    )


@router.get("", response_model=List[ProjectWithScore])
def get_projects(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    accessible_ids = get_accessible_project_ids(db, current_user)
    query = db.query(Project)
    if accessible_ids is not None:
        if not accessible_ids:
            return []
        query = query.filter(Project.id.in_(accessible_ids))
    projects = query.order_by(Project.created_at.desc()).all()
    return [enrich_project_with_score(p) for p in projects]


@router.post("", response_model=ProjectWithScore, status_code=status.HTTP_201_CREATED)
def create_project(
    project_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    role = normalize_role(current_user.role)
    if role == "Viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewer role cannot create projects."
        )

    default_zones = project_in.zones or [
        "Zone A - Excavation & Foundations",
        "Zone B - Scaffold & Elevated Work",
        "Zone C - Material Staging & Transit"
    ]
    project = Project(
        name=project_in.name,
        location=project_in.location,
        status=project_in.status or "Active",
        owner_id=current_user.id,
        zones=default_zones
    )
    db.add(project)
    db.flush()

    db.add(ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role=role
    ))
    db.commit()
    db.refresh(project)
    return enrich_project_with_score(project)


@router.get("/{project_id}", response_model=ProjectWithScore)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = verify_project_access(db, current_user, project_id, require_write=False)
    return enrich_project_with_score(project)


@router.patch("/{project_id}", response_model=ProjectWithScore)
def update_project(
    project_id: int,
    project_in: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = verify_project_access(
        db, current_user, project_id,
        require_write=True,
        allowed_write_roles=["Admin", "Project Manager", "Safety Officer"]
    )

    if project_in.name is not None:
        project.name = project_in.name
    if project_in.location is not None:
        project.location = project_in.location
    if project_in.status is not None:
        project.status = project_in.status
    if project_in.zones is not None:
        project.zones = project_in.zones

    db.commit()
    db.refresh(project)
    return enrich_project_with_score(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = verify_project_access(
        db, current_user, project_id,
        require_write=True,
        allowed_write_roles=["Admin", "Project Manager"]
    )
    db.delete(project)
    db.commit()
    return None


@router.get("/{project_id}/members", response_model=List[ProjectMemberOut])
def list_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(db, current_user, project_id, require_write=False)
    members = db.query(ProjectMember).filter(ProjectMember.project_id == project_id).all()
    out = []
    for m in members:
        u = db.query(User).filter(User.id == m.user_id).first()
        out.append(ProjectMemberOut(
            id=m.id,
            project_id=m.project_id,
            user_id=m.user_id,
            role=m.role,
            user_name=u.name if u else None,
            user_email=u.email if u else None,
            created_at=m.created_at
        ))
    return out


@router.post("/{project_id}/members", response_model=ProjectMemberOut, status_code=status.HTTP_201_CREATED)
def add_project_member(
    project_id: int,
    payload: ProjectMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    verify_project_access(
        db, current_user, project_id,
        require_write=True,
        allowed_write_roles=["Admin", "Project Manager"]
    )
    target_user = db.query(User).filter(User.id == payload.user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found.")

    existing = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == payload.user_id
    ).first()
    if existing:
        existing.role = payload.role
        db.commit()
        db.refresh(existing)
        member = existing
    else:
        member = ProjectMember(
            project_id=project_id,
            user_id=payload.user_id,
            role=payload.role
        )
        db.add(member)
        db.commit()
        db.refresh(member)

    return ProjectMemberOut(
        id=member.id,
        project_id=member.project_id,
        user_id=member.user_id,
        role=member.role,
        user_name=target_user.name,
        user_email=target_user.email,
        created_at=member.created_at
    )
