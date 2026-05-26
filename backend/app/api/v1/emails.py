from __future__ import annotations

from datetime import UTC
from datetime import datetime
from email.message import EmailMessage
from email_validator import EmailNotValidError, validate_email
import mimetypes
from pathlib import Path
import smtplib
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import get_current_user, require_admin
from app.models.email import Email
from app.models.email_attachment import EmailAttachment
from app.models.user import User
from app.storage.attachment_storage import get_attachment_storage
from app.workers.celery_app import celery_app
from app.workers.tasks.email_tasks import ingest_emails as ingest_emails_task

router = APIRouter(prefix="/emails", tags=["emails"])
attachments_router = APIRouter(prefix="/attachments", tags=["attachments"])


class EmailResponse(BaseModel):
    id: UUID
    message_id: str
    subject: str
    sender: str
    recipients: dict
    body_text: str
    body_html: str | None
    sent_at: datetime
    ingested_at: datetime
    project_id: int | None
    raw_headers: dict


class AssignEmailsRequest(BaseModel):
    email_ids: list[UUID] = Field(default_factory=list)
    project_id: int


class UnassignEmailsRequest(BaseModel):
    email_ids: list[UUID] = Field(default_factory=list)


class BulkAssignResponse(BaseModel):
    updated: int


class AttachmentResponse(BaseModel):
    id: UUID
    email_id: UUID
    filename: str
    content_type: str
    size_bytes: int
    cloudinary_public_id: str
    cloudinary_url: str
    checksum: str
    extracted_text: str | None
    extracted_json: dict | None
    preview_image_url: str | None
    processing_status: str
    created_at: datetime


class SignedUrlResponse(BaseModel):
    id: UUID
    url: str


class TriggerIngestionRequest(BaseModel):
    provider: str = Field(default="gmail", pattern="^(gmail|imap|mailhog)$")
    account_id: str = Field(default="default")


class TriggerIngestionResponse(BaseModel):
    task_id: str
    status: str


class IngestionTaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Any | None
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None


class SendTestEmailRequest(BaseModel):
    to: str | None = None
    from_email: str | None = Field(default=None, validation_alias="from", serialization_alias="from")
    subject: str = "Deckify MailHog Test"
    body: str = "MailHog integration test email from Deckify."
    attachments: list[str] = Field(default_factory=list)


class SendTestEmailResponse(BaseModel):
    from_email: str = Field(serialization_alias="from")
    sent_to: str
    subject: str
    smtp_host: str
    smtp_port: int
    message_id: str | None


def _coerce_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            normalized = value.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=UTC)
            return parsed
        except ValueError:
            return None
    return None


def _send_dev_smtp_email(payload: SendTestEmailRequest, authenticated_email: str | None) -> SendTestEmailResponse:
    settings = get_settings()
    if settings.environment.lower() != "development":
        raise HTTPException(status_code=403, detail="Test SMTP email endpoint is only available in development")

    to_email = (payload.to or "").strip()
    if not to_email:
        raise HTTPException(status_code=400, detail="Field 'to' is required")

    try:
        validate_email(to_email, check_deliverability=False)
    except EmailNotValidError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid recipient email: {to_email}") from exc

    from_email = (
        (authenticated_email or "").strip()
        or (payload.from_email or "").strip()
        or settings.default_from_email.strip()
    )
    if not from_email:
        raise HTTPException(status_code=400, detail="No sender email configured")

    try:
        validate_email(from_email, check_deliverability=False)
    except EmailNotValidError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid sender email: {from_email}") from exc

    message = EmailMessage()
    message["From"] = from_email
    message["To"] = to_email
    message["Subject"] = payload.subject
    message.set_content(payload.body)
    message.add_alternative(f"<p>{payload.body}</p>", subtype="html")

    for attachment_path in payload.attachments:
        file_path = Path(attachment_path)
        if not file_path.is_file():
            raise HTTPException(status_code=400, detail=f"Attachment not found: {attachment_path}")

        content = file_path.read_bytes()
        content_type, _ = mimetypes.guess_type(file_path.name)
        if content_type and "/" in content_type:
            maintype, subtype = content_type.split("/", 1)
        else:
            maintype, subtype = "application", "octet-stream"

        message.add_attachment(
            content,
            maintype=maintype,
            subtype=subtype,
            filename=file_path.name,
        )

    with smtplib.SMTP(host=settings.smtp_host, port=settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message, from_addr=from_email, to_addrs=[to_email])

    return SendTestEmailResponse(
        from_email=from_email,
        sent_to=to_email,
        subject=payload.subject,
        smtp_host=settings.smtp_host,
        smtp_port=settings.smtp_port,
        message_id=message.get("Message-ID"),
    )


@router.post("/ingest", response_model=TriggerIngestionResponse, summary="Trigger email ingestion (admin only)")
def trigger_ingestion(
    payload: TriggerIngestionRequest,
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    task = ingest_emails_task.delay(provider=payload.provider, account_id=payload.account_id)
    return TriggerIngestionResponse(task_id=str(task.id), status="queued")


@router.post(
    "/send-test-email",
    response_model=SendTestEmailResponse,
    summary="Send development test email via SMTP (admin only)",
)
def send_test_email(
    payload: SendTestEmailRequest,
    current_user: User = Depends(get_current_user),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    authenticated_email = current_user.email if current_user else None
    return _send_dev_smtp_email(payload, authenticated_email=authenticated_email)


@router.get(
    "/ingest/{task_id}",
    response_model=IngestionTaskStatusResponse,
    summary="Get ingestion task status (admin only)",
)
def get_ingestion_status(
    task_id: str,
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    result = celery_app.AsyncResult(task_id)
    metadata = celery_app.backend.get_task_meta(task_id)

    status = str(result.status or "PENDING").upper()

    started_at = _coerce_datetime(metadata.get("started_at"))
    if started_at is None:
        started_at = _coerce_datetime(metadata.get("date_started"))

    finished_at = _coerce_datetime(metadata.get("finished_at"))
    if finished_at is None:
        finished_at = _coerce_datetime(metadata.get("date_done"))

    response_result: Any | None = None
    response_error: str | None = None

    if status == "FAILURE":
        response_error = str(result.result) if result.result is not None else "Task failed"
    elif status == "SUCCESS":
        response_result = result.result
    elif status == "STARTED":
        info = result.info
        response_result = info if isinstance(info, dict) else None

    return IngestionTaskStatusResponse(
        task_id=task_id,
        status=status,
        result=response_result,
        error=response_error,
        started_at=started_at,
        finished_at=finished_at,
    )


@router.get("", response_model=list[EmailResponse], summary="List emails (admin only)")
def list_emails(
    from_date: datetime | None = Query(default=None, alias="from"),
    to_date: datetime | None = Query(default=None, alias="to"),
    unassigned: bool = Query(default=False),
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    query = db.query(Email)

    if from_date:
        query = query.filter(Email.sent_at >= from_date)
    if to_date:
        query = query.filter(Email.sent_at <= to_date)
    if unassigned:
        query = query.filter(Email.project_id.is_(None))

    return query.order_by(Email.sent_at.desc()).all()


@router.post("/assign", response_model=BulkAssignResponse, summary="Assign emails to project (admin only)")
def assign_emails(
    payload: AssignEmailsRequest,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    if not payload.email_ids:
        return BulkAssignResponse(updated=0)

    updated = (
        db.query(Email)
        .filter(Email.id.in_(payload.email_ids))
        .update({Email.project_id: payload.project_id}, synchronize_session=False)
    )
    db.commit()
    return BulkAssignResponse(updated=int(updated or 0))


@router.post("/unassign", response_model=BulkAssignResponse, summary="Unassign emails from projects (admin only)")
def unassign_emails(
    payload: UnassignEmailsRequest,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    if not payload.email_ids:
        return BulkAssignResponse(updated=0)

    updated = (
        db.query(Email)
        .filter(Email.id.in_(payload.email_ids))
        .update({Email.project_id: None}, synchronize_session=False)
    )
    db.commit()
    return BulkAssignResponse(updated=int(updated or 0))


@router.get("/{id}/attachments", response_model=list[AttachmentResponse], summary="List email attachments (admin only)")
def list_email_attachments(
    id: UUID,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    email = db.get(Email, id)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")

    return db.query(EmailAttachment).filter(EmailAttachment.email_id == id).order_by(EmailAttachment.created_at.desc()).all()


@attachments_router.get("/{id}/download", response_model=SignedUrlResponse, summary="Get signed download URL (admin only)")
def get_attachment_download_url(
    id: UUID,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    attachment = db.get(EmailAttachment, id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")

    storage = get_attachment_storage()
    url = storage.get_download_url(attachment.cloudinary_public_id, as_attachment=True)
    return SignedUrlResponse(id=id, url=url)


@attachments_router.get("/{id}/preview", response_model=SignedUrlResponse, summary="Get signed preview URL (admin only)")
def get_attachment_preview_url(
    id: UUID,
    db: Session = Depends(get_db),
    _admin_claims: dict[str, str] = Depends(require_admin),
):
    attachment = db.get(EmailAttachment, id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Attachment not found")

    storage = get_attachment_storage()
    url = attachment.preview_image_url or storage.get_preview_url(attachment.cloudinary_public_id)
    return SignedUrlResponse(id=id, url=url)
