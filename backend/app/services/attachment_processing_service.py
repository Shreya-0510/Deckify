from __future__ import annotations

import io
import json
import logging
from pathlib import Path

import httpx
import pandas as pd
from docx import Document
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.models.email_attachment import EmailAttachment
from app.storage.attachment_storage import AttachmentStorage

logger = logging.getLogger(__name__)


class AttachmentProcessingService:
    def __init__(self, db: Session, storage: AttachmentStorage):
        self.db = db
        self.storage = storage

    @staticmethod
    def _is_processed(value: str | None) -> bool:
        return value == "processed"

    def get_attachment(self, attachment_id: str) -> EmailAttachment | None:
        return self.db.get(EmailAttachment, attachment_id)

    def _load_bytes(self, attachment: EmailAttachment) -> bytes:
        url = self.storage.get_download_url(attachment.cloudinary_public_id, as_attachment=False)

        if url.startswith("file://"):
            file_path = Path(url[7:])
            return file_path.read_bytes()

        response = httpx.get(url, timeout=30)
        response.raise_for_status()
        return response.content

    def _mark_failed(self, attachment: EmailAttachment, reason: str) -> None:
        attachment.processing_status = "failed"
        attachment.extracted_text = reason[:2000]
        self.db.add(attachment)
        self.db.commit()

    def extract_pdf_text(self, attachment_id: str) -> dict:
        attachment = self.get_attachment(attachment_id)
        if not attachment:
            return {"status": "skipped", "reason": "not_found"}
        if self._is_processed(attachment.processing_status) and attachment.extracted_text:
            return {"status": "already_processed"}

        try:
            content = self._load_bytes(attachment)
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
            attachment.extracted_text = text
            attachment.processing_status = "processed"
            self.db.add(attachment)
            self.db.commit()
            return {"status": "processed", "chars": len(text)}
        except Exception as exc:  # noqa: BLE001
            logger.error('{"event":"extract_pdf_failed","attachment_id":"%s","error":"%s"}', attachment_id, str(exc))
            self._mark_failed(attachment, str(exc))
            return {"status": "failed"}

    def extract_docx_text(self, attachment_id: str) -> dict:
        attachment = self.get_attachment(attachment_id)
        if not attachment:
            return {"status": "skipped", "reason": "not_found"}
        if self._is_processed(attachment.processing_status) and attachment.extracted_text:
            return {"status": "already_processed"}

        try:
            content = self._load_bytes(attachment)
            doc = Document(io.BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in doc.paragraphs).strip()
            attachment.extracted_text = text
            attachment.processing_status = "processed"
            self.db.add(attachment)
            self.db.commit()
            return {"status": "processed", "chars": len(text)}
        except Exception as exc:  # noqa: BLE001
            logger.error('{"event":"extract_docx_failed","attachment_id":"%s","error":"%s"}', attachment_id, str(exc))
            self._mark_failed(attachment, str(exc))
            return {"status": "failed"}

    def extract_tables_from_spreadsheet(self, attachment_id: str) -> dict:
        attachment = self.get_attachment(attachment_id)
        if not attachment:
            return {"status": "skipped", "reason": "not_found"}
        if self._is_processed(attachment.processing_status) and attachment.extracted_json:
            return {"status": "already_processed"}

        try:
            content = self._load_bytes(attachment)
            suffix = Path(attachment.filename).suffix.lower()

            if suffix == ".csv":
                df = pd.read_csv(io.BytesIO(content))
                data = df.to_dict(orient="records")
                extracted = {"format": "csv", "rows": data, "columns": list(df.columns)}
            else:
                sheets = pd.read_excel(io.BytesIO(content), sheet_name=None)
                extracted = {
                    "format": "excel",
                    "sheets": {
                        name: {
                            "columns": list(frame.columns),
                            "rows": frame.to_dict(orient="records"),
                        }
                        for name, frame in sheets.items()
                    },
                }

            attachment.extracted_json = extracted
            attachment.extracted_text = json.dumps(extracted)[:4000]
            attachment.processing_status = "processed"
            self.db.add(attachment)
            self.db.commit()
            return {"status": "processed"}
        except Exception as exc:  # noqa: BLE001
            logger.error('{"event":"extract_table_failed","attachment_id":"%s","error":"%s"}', attachment_id, str(exc))
            self._mark_failed(attachment, str(exc))
            return {"status": "failed"}

    def generate_preview_image(self, attachment_id: str) -> dict:
        attachment = self.get_attachment(attachment_id)
        if not attachment:
            return {"status": "skipped", "reason": "not_found"}
        if attachment.preview_image_url:
            return {"status": "already_processed"}

        try:
            preview_url = self.storage.create_preview_asset(attachment.cloudinary_public_id, attachment.content_type)
            attachment.preview_image_url = preview_url
            if attachment.processing_status == "pending":
                attachment.processing_status = "processed"
            self.db.add(attachment)
            self.db.commit()
            return {"status": "processed", "preview_url": preview_url}
        except Exception as exc:  # noqa: BLE001
            logger.error('{"event":"generate_preview_failed","attachment_id":"%s","error":"%s"}', attachment_id, str(exc))
            self._mark_failed(attachment, str(exc))
            return {"status": "failed"}
