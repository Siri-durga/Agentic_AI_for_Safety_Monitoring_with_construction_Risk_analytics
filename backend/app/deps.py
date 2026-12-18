from typing import Optional, List
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.database import get_db
from app.security import decode_access_token
from app.models import User, Project, ProjectMember

security_scheme = HTTPBearer(auto_error=False)

VALID_ROLES = ["Admin", "Safety Officer", "Project Manager", "Viewer"]


def normalize_role(role: Optional[str]) -> str:
    """Maps legacy role strings ('admin', 'user') and canonical strings cleanly."""
    if not role:
        return "Viewer"
    low = role.strip().lower()
    if low == "admin":
        return "Admin"
    if low in ("safety officer", "safety_officer", "user"):
        return "Safety Officer"
    if low in ("project manager", "project_manager", "manager"):
        return "Project Manager"
    if low == "viewer":
        return "Viewer"
    return "Viewer"


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials:
        raise credentials_exception

    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise credentials_exception

    user_id = payload.get("sub")
    if not user_id:
        raise credentials_exception

    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
    except Exception:
        raise credentials_exception

    if user is None or not user.is_active:
        raise credentials_exception

    return user


def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_db)
) -> Optional[User]:
    if not credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    try:
        user = db.query(User).filter(User.id == int(user_id)).first()
        if user and user.is_active:
            return user
        return None
    except Exception:
        return None


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing canonical RBAC roles."""
    allowed_norm = {normalize_role(r) for r in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_role = normalize_role(current_user.role)
        if user_role not in allowed_norm:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(sorted(allowed_norm))}."
            )
        return current_user

    return _checker


def get_accessible_project_ids(db: Session, user: User) -> Optional[List[int]]:
    """
    Returns None if user is Admin (unrestricted access),
    or a list of authorized project IDs for non-admin users.
    """
    if normalize_role(user.role) == "Admin":
        return None

    owned_ids = [row[0] for row in db.query(Project.id).filter(Project.owner_id == user.id).all()]
    member_ids = [row[0] for row in db.query(ProjectMember.project_id).filter(ProjectMember.user_id == user.id).all()]
    return sorted(list(set(owned_ids + member_ids)))


def verify_project_access(
    db: Session,
    user: User,
    project_id: int,
    require_write: bool = False,
    allowed_write_roles: Optional[List[str]] = None
) -> Project:
    """
    Enforces project existence (404), ownership/membership (403), and RBAC write access (403).
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with ID {project_id} not found."
        )

    role = normalize_role(user.role)
    if role != "Admin":
        is_owner = project.owner_id == user.id
        membership = db.query(ProjectMember).filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id
        ).first()
        if not is_owner and not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: you are not authorized to access this project."
            )

    if require_write:
        if role == "Viewer":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Viewer role has read-only access and cannot modify project resources."
            )
        if allowed_write_roles:
            allowed_norm = {normalize_role(r) for r in allowed_write_roles}
            if role not in allowed_norm:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Role '{role}' is not authorized for this operation."
                )

    return project
