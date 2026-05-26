from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user, require_admin
from app.models.project import Project
from app.models.user import User

router = APIRouter(prefix="/projects", tags=["projects"])


class CreateProjectRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    department: str = Field(..., min_length=1, max_length=255)
    description: str | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    department: str
    description: str | None = None
    created_by: int
    created_at: datetime


class DeleteProjectResponse(BaseModel):
    id: int
    deleted: bool


@router.post("", response_model=ProjectResponse, summary="Create project (admin only)")
def create_project(
    payload: CreateProjectRequest,
    db: Session = Depends(get_db),
    admin_claims: dict[str, str] = Depends(require_admin),
):
    created_by = int(admin_claims["sub"])
    project = Project(
        name=payload.name.strip(),
        department=payload.department.strip(),
        description=payload.description,
        created_by=created_by,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectResponse], summary="List projects")
def list_projects(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    projects = db.query(Project).order_by(Project.created_at.desc(), Project.id.desc()).all()
    return projects


@router.delete("/{id}", response_model=DeleteProjectResponse, summary="Delete project (admin only)")
def delete_project(
    id: int,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    project = db.get(Project, id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    db.delete(project)
    db.commit()
    return DeleteProjectResponse(id=id, deleted=True)