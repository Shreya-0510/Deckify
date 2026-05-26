import json
import logging
import random
import time
from datetime import datetime, timezone
from uuid import UUID

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.email import Email
from app.models.email_attachment import EmailAttachment
from app.models.project import Project
from app.models.template import Template
from app.services.deck_generation_service import DeckGenerationService
from app.services.job_service import JobService
from app.workers.celery_app import celery_app

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = [2, 5, 10]
logger = logging.getLogger(__name__)


def _load_projects_context(db, input_json: dict) -> list[dict]:
    raw_ids = input_json.get("projectIds")
    selected_ids: list[int] = []

    if isinstance(raw_ids, list):
        for value in raw_ids:
            if isinstance(value, int):
                selected_ids.append(value)

    if selected_ids:
        projects = db.query(Project).filter(Project.id.in_(selected_ids)).order_by(Project.id.asc()).all()
    else:
        projects = db.query(Project).order_by(Project.id.asc()).all()

    return [
        {
            "id": project.id,
            "name": project.name,
            "department": project.department,
            "description": project.description,
            "created_by": project.created_by,
            "created_at": project.created_at.isoformat() if project.created_at else None,
        }
        for project in projects
    ]


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _load_email_context(db, input_json: dict) -> dict:
    query = db.query(Email)

    raw_ids = input_json.get("projectIds")
    selected_ids: list[int] = []
    if isinstance(raw_ids, list):
        for value in raw_ids:
            if isinstance(value, int):
                selected_ids.append(value)

    if selected_ids:
        query = query.filter(Email.project_id.in_(selected_ids))

    start_date = _parse_iso_datetime(input_json.get("startDate"))
    end_date = _parse_iso_datetime(input_json.get("endDate"))
    if start_date:
        query = query.filter(Email.sent_at >= start_date)
    if end_date:
        query = query.filter(Email.sent_at <= end_date)

    emails = query.order_by(Email.sent_at.desc()).limit(500).all()
    if not emails:
        return {
            "raw_text_blobs": [],
            "structured_tables": [],
            "images": [],
            "email_count": 0,
            "attachment_count": 0,
        }

    email_ids = [email.id for email in emails]
    attachments = db.query(EmailAttachment).filter(EmailAttachment.email_id.in_(email_ids)).all()

    raw_text_blobs: list[str] = []
    structured_tables: list[dict] = []
    images: list[str] = []

    for email in emails:
        raw_text_blobs.append(
            f"Subject: {email.subject}\nSender: {email.sender}\nSent: {email.sent_at.isoformat()}\nBody:\n{email.body_text}"
        )

    for attachment in attachments:
        if attachment.extracted_text:
            raw_text_blobs.append(
                f"Attachment {attachment.filename} ({attachment.content_type})\n{attachment.extracted_text}"
            )
        if attachment.extracted_json:
            structured_tables.append(
                {
                    "attachment_id": str(attachment.id),
                    "filename": attachment.filename,
                    "content_type": attachment.content_type,
                    "data": attachment.extracted_json,
                }
            )
        if attachment.preview_image_url:
            images.append(attachment.preview_image_url)

    return {
        "raw_text_blobs": raw_text_blobs,
        "structured_tables": structured_tables,
        "images": images,
        "email_count": len(emails),
        "attachment_count": len(attachments),
    }


@celery_app.task(bind=True, name="app.workers.tasks.deck_tasks.process_deck_job")
def process_deck_job(self, job_id: str):
    settings = get_settings()
    db = SessionLocal()
    generated_file_path = None

    try:
        job_service = JobService(db)
        job_uuid = UUID(job_id)

        job = job_service.mark_running(job_uuid)
        if not job:
            return

        time.sleep(1)
        job_service.mark_processing_progress(job_uuid, 40)

        time.sleep(1)
        job_service.mark_processing_progress(job_uuid, 70)

        time.sleep(1)

        if settings.deck_fail_prob > 0 and random.random() < settings.deck_fail_prob:
            raise RuntimeError(f"Injected deck failure (DECK_FAIL_PROB={settings.deck_fail_prob})")

        template_id = (job.input_json or {}).get("templateId")
        if not isinstance(template_id, int):
            raise RuntimeError("templateId is required for deck generation")

        template = db.get(Template, template_id)
        if not template or template.deleted_at is not None:
            raise RuntimeError("Template not found")
        if template.status != "READY":
            raise RuntimeError("Template is not READY")

        projects_context = _load_projects_context(db, job.input_json or {})
        email_context = _load_email_context(db, job.input_json or {})

        deck_generation_service = DeckGenerationService(db)
        generated_asset = deck_generation_service.generate(
            job_id=job_id,
            template=template,
            projects_context=projects_context,
            email_context=email_context,
        )
        generated_file_path = generated_asset.file_path

        result_json = {
            "filename": f"deck_{job_id}.pptx",
            "filePath": generated_asset.file_path,
            "downloadUrl": generated_asset.file_url,
            "storageBackend": generated_asset.storage_backend,
            "projects": projects_context,
            "projectCount": len(projects_context),
            "raw_text_blobs": email_context["raw_text_blobs"],
            "structured_tables": email_context["structured_tables"],
            "images": email_context["images"],
            "emailCount": email_context["email_count"],
            "attachmentCount": email_context["attachment_count"],
        }
        job_service.mark_success(job_uuid, result_json=result_json)
    except Exception as error:
        logger.warning(
            json.dumps(
                {
                    "event": "job_task_exception",
                    "job_id": job_id,
                    "retry_attempt": int(self.request.retries or 0),
                    "error_text": str(error),
                }
            )
        )

        if generated_file_path:
            try:
                from pathlib import Path

                path = Path(generated_file_path)
                if path.exists():
                    path.unlink(missing_ok=True)
            except Exception:
                pass

        retries = int(self.request.retries or 0)
        if retries < MAX_RETRIES:
            countdown = RETRY_BACKOFF_SECONDS[min(retries, len(RETRY_BACKOFF_SECONDS) - 1)]
            raise self.retry(exc=error, countdown=countdown)

        try:
            job_service = JobService(db)
            job_service.mark_failed(UUID(job_id), str(error))
        except Exception:
            pass
        raise
    finally:
        db.close()
