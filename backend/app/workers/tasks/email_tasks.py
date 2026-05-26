from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.db import SessionLocal
from app.models.email_attachment import EmailAttachment
from app.services.attachment_processing_service import AttachmentProcessingService
from app.services.email_ingestion_service import EmailIngestionService
from app.storage.attachment_storage import get_attachment_storage
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _dispatch_processing_tasks(attachment_id: str, filename: str) -> None:
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        extract_text_from_pdf.delay(attachment_id)
        generate_image_preview.delay(attachment_id)
        return

    if suffix == ".docx":
        extract_text_from_docx.delay(attachment_id)
        return

    if suffix in {".csv", ".xlsx", ".xls"}:
        extract_tables_from_excel_csv.delay(attachment_id)
        return

    if suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
        generate_image_preview.delay(attachment_id)
        return


@celery_app.task(bind=True, name="app.workers.tasks.email_tasks.ingest_emails")
def ingest_emails(self, provider: str, account_id: str):
    db = SessionLocal()
    try:
        self.update_state(
            state="STARTED",
            meta={
                "provider": provider,
                "account_id": account_id,
                "processed_count": 0,
                "attachments_uploaded_count": 0,
                "stage": "fetching",
            },
        )

        storage = get_attachment_storage()
        service = EmailIngestionService(db=db, storage=storage)
        result = service.ingest(provider=provider, account_id=account_id)

        self.update_state(
            state="STARTED",
            meta={
                "provider": provider,
                "account_id": account_id,
                "processed_count": int(result.get("processed_count", 0)),
                "attachments_uploaded_count": int(result.get("attachments_uploaded_count", 0)),
                "emails_fetched": int(result.get("emails_fetched", 0)),
                "stage": "dispatching_attachment_tasks",
            },
        )

        new_attachments = (
            db.query(EmailAttachment)
            .filter(EmailAttachment.processing_status == "pending")
            .order_by(EmailAttachment.created_at.desc())
            .limit(100)
            .all()
        )

        for attachment in new_attachments:
            _dispatch_processing_tasks(str(attachment.id), attachment.filename)

        logger.info(json.dumps({"event": "email_ingestion_completed", **result}))
        return result
    finally:
        db.close()


@celery_app.task(bind=True, name="app.workers.tasks.email_tasks.extract_text_from_pdf")
def extract_text_from_pdf(self, attachment_id: str):
    db = SessionLocal()
    try:
        service = AttachmentProcessingService(db=db, storage=get_attachment_storage())
        return service.extract_pdf_text(attachment_id)
    finally:
        db.close()


@celery_app.task(bind=True, name="app.workers.tasks.email_tasks.extract_text_from_docx")
def extract_text_from_docx(self, attachment_id: str):
    db = SessionLocal()
    try:
        service = AttachmentProcessingService(db=db, storage=get_attachment_storage())
        return service.extract_docx_text(attachment_id)
    finally:
        db.close()


@celery_app.task(bind=True, name="app.workers.tasks.email_tasks.extract_tables_from_excel_csv")
def extract_tables_from_excel_csv(self, attachment_id: str):
    db = SessionLocal()
    try:
        service = AttachmentProcessingService(db=db, storage=get_attachment_storage())
        return service.extract_tables_from_spreadsheet(attachment_id)
    finally:
        db.close()


@celery_app.task(bind=True, name="app.workers.tasks.email_tasks.generate_image_preview")
def generate_image_preview(self, attachment_id: str):
    db = SessionLocal()
    try:
        service = AttachmentProcessingService(db=db, storage=get_attachment_storage())
        return service.generate_preview_image(attachment_id)
    finally:
        db.close()
