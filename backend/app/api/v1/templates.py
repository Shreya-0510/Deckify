from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import get_current_user, require_admin
from app.models.template_placeholder import TemplatePlaceholder
from app.models.template_slide import TemplateSlide
from app.models.template import Template
from app.models.user import User
from app.storage.presentation_storage import StoredPresentationAsset, get_presentation_storage
from app.workers.celery_app import celery_app
from app.workers.tasks.template_tasks import infer_template_schema

router = APIRouter(prefix="/templates", tags=["templates"])


class TemplateResponse(BaseModel):
    id: int
    name: str
    file_url: str | None
    file_path: str | None
    storage_backend: str
    status: str
    inference_task_id: str | None
    inference_error: str | None
    uploaded_by: int
    created_at: str


def _to_response(template: Template) -> TemplateResponse:
    return TemplateResponse(
        id=template.id,
        name=template.name,
        file_url=template.file_url,
        file_path=template.file_path,
        storage_backend=template.storage_backend,
        status=template.status,
        inference_task_id=template.inference_task_id,
        inference_error=template.inference_error,
        uploaded_by=template.uploaded_by,
        created_at=template.created_at.isoformat() if template.created_at else "",
    )


def _validate_pptx(filename: str, file_size: int) -> None:
    settings = get_settings()
    max_size_bytes = settings.template_max_file_size_mb * 1024 * 1024

    extension = Path(filename).suffix.lower()
    if extension != ".pptx":
        raise HTTPException(status_code=400, detail="Only .pptx template files are allowed")

    if file_size <= 0:
        raise HTTPException(status_code=400, detail="Uploaded template file is empty")

    if file_size > max_size_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Template file exceeds {settings.template_max_file_size_mb}MB limit",
        )


@router.get("", response_model=list[TemplateResponse], summary="List templates")
def list_templates(
    include_all: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Template).filter(Template.deleted_at.is_(None))
    if not include_all:
        query = query.filter(Template.status == "READY")
    elif current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can list all templates")

    templates = query.order_by(Template.created_at.desc(), Template.id.desc()).all()
    return [_to_response(item) for item in templates]


def _upload_template_impl(
    *,
    filename: str,
    file_bytes: bytes,
    content_type: str,
    name: str | None,
    db: Session,
    admin_claims: dict[str, str],
) -> TemplateResponse:
    _validate_pptx(filename, len(file_bytes))

    storage = get_presentation_storage()
    upload = storage.upload_template(file_bytes=file_bytes, filename=filename, content_type=content_type)

    template = Template(
        name=(name or Path(filename).stem).strip() or Path(filename).stem,
        file_url=upload.file_url,
        file_path=upload.file_path,
        storage_backend=upload.storage_backend,
        status="INFERRING",
        uploaded_by=int(admin_claims["sub"]),
    )
    db.add(template)
    db.commit()
    db.refresh(template)

    task = infer_template_schema.delay(template.id)
    template.inference_task_id = task.id
    db.add(template)
    db.commit()
    db.refresh(template)
    return _to_response(template)


@router.post("", response_model=TemplateResponse, summary="Upload template (admin only)")
async def upload_template(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    db: Session = Depends(get_db),
    admin_claims: dict[str, str] = Depends(require_admin),
):
    filename = file.filename or "template.pptx"
    file_bytes = await file.read()
    return _upload_template_impl(
        filename=filename,
        file_bytes=file_bytes,
        content_type=file.content_type or "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        name=name,
        db=db,
        admin_claims=admin_claims,
    )


@router.post("/upload", response_model=TemplateResponse, summary="Upload template (admin only)")
async def upload_template_alias(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    db: Session = Depends(get_db),
    admin_claims: dict[str, str] = Depends(require_admin),
):
    filename = file.filename or "template.pptx"
    file_bytes = await file.read()
    return _upload_template_impl(
        filename=filename,
        file_bytes=file_bytes,
        content_type=file.content_type or "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        name=name,
        db=db,
        admin_claims=admin_claims,
    )


@router.delete("/{id}", status_code=204, summary="Delete template (admin only)")
def delete_template(
    id: int,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    template = db.get(Template, id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    if template.inference_task_id and template.status == "INFERRING":
        celery_app.control.revoke(template.inference_task_id, terminate=True)

    storage_data = StoredPresentationAsset(
        storage_backend=template.storage_backend,
        file_url=template.file_url,
        file_path=template.file_path,
        public_id=template.file_path if template.storage_backend == "cloudinary" else None,
    )

    try:
        get_presentation_storage().delete_template(storage_data)
    except Exception:
        pass

    slide_ids = [item.id for item in db.query(TemplateSlide.id).filter(TemplateSlide.template_id == template.id).all()]
    if slide_ids:
        db.query(TemplatePlaceholder).filter(TemplatePlaceholder.template_slide_id.in_([sid for (sid,) in slide_ids])).delete(synchronize_session=False)
    db.query(TemplateSlide).filter(TemplateSlide.template_id == template.id).delete(synchronize_session=False)

    template.deleted_at = datetime.now(timezone.utc)
    template.status = "DELETED"
    template.inference_error = None
    template.file_path = None
    template.file_url = None
    db.commit()


@router.post("/{id}/cancel", response_model=TemplateResponse, summary="Cancel template inference (admin only)")
def cancel_template_inference(
    id: int,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    template = db.get(Template, id)
    if not template or template.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Template not found")

    if template.status != "INFERRING":
        raise HTTPException(status_code=409, detail="Template inference is not running")

    if template.inference_task_id:
        celery_app.control.revoke(template.inference_task_id, terminate=True)

    template.status = "FAILED"
    template.inference_error = "Inference cancelled"
    db.add(template)
    db.commit()
    db.refresh(template)
    return _to_response(template)