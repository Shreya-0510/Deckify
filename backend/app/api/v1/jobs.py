from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services.job_service import JobService

v1_router = APIRouter(prefix="/jobs", tags=["jobs"])
compat_router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobResponse(BaseModel):
    id: str = Field(..., description="Job UUID")
    type: str = Field(..., description="Job type")
    status: str = Field(..., description="Job status: queued|processing|succeeded|failed")
    progress: int = Field(..., description="Progress percentage")
    input_json: dict = Field(..., description="Input payload used for processing")
    result_json: dict | None = Field(default=None, description="Result payload when job succeeds")
    downloadUrl: str | None = Field(default=None, description="Convenience download URL when available")
    error_text: str | None = Field(default=None, description="Failure message when status=failed")
    created_by: int = Field(..., description="Creator user id")
    created_at: datetime = Field(..., description="Job creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    started_at: datetime | None = Field(default=None, description="Processing start timestamp")
    completed_at: datetime | None = Field(default=None, description="Completion timestamp (if completed)")
    duration_ms: int | None = Field(default=None, description="Execution duration in milliseconds when completed")
    finished_at: datetime | None = Field(default=None, description="Deprecated alias for completed_at")


def _get_job_impl(job_id: UUID, db: Session) -> JobResponse:
    job_service = JobService(db)
    job = job_service.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    download_url = None
    if job.result_json and isinstance(job.result_json, dict):
        download_url = job.result_json.get("downloadUrl")

    duration_ms = None
    if job.started_at and job.finished_at:
        duration_ms = max(0, int((job.finished_at - job.started_at).total_seconds() * 1000))

    return JobResponse(
        id=str(job.id),
        type=job.type,
        status=job.status,
        progress=job.progress,
        input_json=job.input_json,
        result_json=job.result_json,
        downloadUrl=download_url,
        error_text=job.error_text,
        created_by=job.created_by,
        created_at=job.created_at,
        updated_at=job.updated_at,
        started_at=job.started_at,
        completed_at=job.finished_at,
        duration_ms=duration_ms,
        finished_at=job.finished_at,
    )


@v1_router.get("/{id}", response_model=JobResponse, summary="Get job status by id")
def get_job_v1(
    id: UUID,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return _get_job_impl(id, db)


@compat_router.get("/{id}", response_model=JobResponse, summary="Get job status by id (compat)")
def get_job_compat(
    id: UUID,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return _get_job_impl(id, db)
