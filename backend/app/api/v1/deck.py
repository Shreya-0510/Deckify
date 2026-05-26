import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.db import get_db
from app.core.security import get_current_user
from app.models.template import Template
from app.models.user import User
from app.services.deck_service import DeckService
from app.services.job_service import JobService

v1_router = APIRouter(prefix="/deck", tags=["deck"])
compat_router = APIRouter(prefix="/deck", tags=["deck"])
v1_decks_router = APIRouter(prefix="/decks", tags=["deck"])
compat_decks_router = APIRouter(prefix="/decks", tags=["deck"])


class GenerateDeckRequest(BaseModel):
    templateId: int = Field(..., ge=1, description="Template identifier")
    startDate: str | None = Field(default=None, description="Optional ISO date filter start")
    endDate: str | None = Field(default=None, description="Optional ISO date filter end")
    projectId: int | None = Field(default=None, description="Optional project scope filter")
    projectIds: list[int] | None = Field(default=None, description="Optional list of selected project IDs")


class GenerateDeckResponse(BaseModel):
    jobId: str = Field(..., description="Job UUID")
    status: str = Field(..., description="Initial async job status")
    createdAt: datetime = Field(..., description="Job creation timestamp")


class LegacyGenerateDeckResponse(BaseModel):
    downloadUrl: str = Field(..., description="Relative URL to generated deck artifact")
    filename: str = Field(..., description="Generated artifact filename")


class ProcessingDeckResponse(BaseModel):
    jobId: str = Field(..., description="Job UUID")
    status: str = Field(..., description="Processing state for compatibility polling")


@v1_router.post(
    "/generate",
    response_model=GenerateDeckResponse,
    summary="Create async deck generation job",
)
@v1_decks_router.post(
    "/generate",
    response_model=GenerateDeckResponse,
    summary="Create async deck generation job",
)
def generate_deck_v1(
    request: GenerateDeckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    template = db.get(Template, request.templateId)
    if not template or template.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Template not found")
    if template.status != "READY":
        raise HTTPException(status_code=409, detail="Template is still processing")

    payload = request.model_dump()
    if request.projectIds is None and request.projectId is not None:
        payload["projectIds"] = [request.projectId]

    job_service = JobService(db)
    deck_service = DeckService(job_service)

    job = deck_service.enqueue_deck_generation(payload=payload, user_id=current_user.id)

    return GenerateDeckResponse(
        jobId=str(job.id),
        status=job.status,
        createdAt=job.created_at,
    )


@compat_router.post(
    "/generate",
    response_model=LegacyGenerateDeckResponse,
    responses={202: {"model": ProcessingDeckResponse, "description": "Job accepted and still processing"}},
    summary="Legacy compatible deck generation",
)
@compat_decks_router.post(
    "/generate",
    response_model=LegacyGenerateDeckResponse,
    responses={202: {"model": ProcessingDeckResponse, "description": "Job accepted and still processing"}},
    summary="Legacy compatible deck generation",
)
def generate_deck_compat(
    request: GenerateDeckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Temporary compatibility bridge: keep legacy sync response shape for old clients,
    # but return 202 + job info if async processing doesn't finish quickly.
    template = db.get(Template, request.templateId)
    if not template or template.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Template not found")
    if template.status != "READY":
        raise HTTPException(status_code=409, detail="Template is still processing")

    payload = request.model_dump()
    if request.projectIds is None and request.projectId is not None:
        payload["projectIds"] = [request.projectId]

    job_service = JobService(db)
    deck_service = DeckService(job_service)
    job = deck_service.enqueue_deck_generation(payload=payload, user_id=current_user.id)
    db.close()

    timeout_seconds = 2
    poll_interval_seconds = 0.25
    elapsed = 0.0

    while elapsed < timeout_seconds:
        poll_db = SessionLocal()
        try:
            poll_job_service = JobService(poll_db)
            current = poll_job_service.get(job.id)
        finally:
            poll_db.close()

        if current and current.status == "succeeded":
            result = current.result_json or {}
            download_url = result.get("downloadUrl")
            filename = result.get("filename")
            if not download_url or not filename:
                raise HTTPException(status_code=500, detail="Job succeeded without output payload")
            return LegacyGenerateDeckResponse(downloadUrl=download_url, filename=filename)

        if current and current.status == "failed":
            message = current.error_text or "Failed to generate deck"
            raise HTTPException(status_code=500, detail=message)

        time.sleep(poll_interval_seconds)
        elapsed += poll_interval_seconds

    return JSONResponse(
        status_code=202,
        content=ProcessingDeckResponse(jobId=str(job.id), status="processing").model_dump(),
    )
