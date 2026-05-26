from __future__ import annotations

import hashlib
import logging
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.email import Email
from app.models.email_attachment import EmailAttachment
from app.storage.attachment_storage import AttachmentStorage

logger = logging.getLogger(__name__)


@dataclass
class IngestedAttachmentPayload:
    filename: str
    content_type: str
    content: bytes


@dataclass
class IngestedEmailPayload:
    message_id: str
    subject: str
    sender: str
    recipients: list[str]
    body_text: str
    body_html: str | None
    sent_at: datetime
    raw_headers: dict[str, Any]
    attachments: list[IngestedAttachmentPayload]


class MailhogEmailProviderClient:
    def __init__(self):
        self.settings = get_settings()

    @staticmethod
    def _safe_datetime_from_header(value: str | None) -> datetime:
        if not value:
            return datetime.now(timezone.utc)

        try:
            parsed = parsedate_to_datetime(value)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except Exception:  # noqa: BLE001
            return datetime.now(timezone.utc)

    @staticmethod
    def _decode_text_part(part, payload_bytes: bytes) -> str:
        charset = part.get_content_charset() or "utf-8"
        try:
            return payload_bytes.decode(charset, errors="replace")
        except Exception:  # noqa: BLE001
            return payload_bytes.decode("utf-8", errors="replace")

    def _parse_mailhog_raw_message(self, mailhog_id: str, raw_bytes: bytes) -> IngestedEmailPayload:
        message = BytesParser(policy=policy.default).parsebytes(raw_bytes)

        headers = dict(message.items())
        recipients = [addr for _, addr in getaddresses(message.get_all("to", [])) if addr]
        recipients += [addr for _, addr in getaddresses(message.get_all("cc", [])) if addr]
        recipients += [addr for _, addr in getaddresses(message.get_all("bcc", [])) if addr]

        attachments: list[IngestedAttachmentPayload] = []
        body_text = ""
        body_html: str | None = None

        if message.is_multipart():
            for part in message.walk():
                if part.get_content_maintype() == "multipart":
                    continue

                content_type = part.get_content_type()
                payload = part.get_payload(decode=True) or b""
                filename = part.get_filename()
                disposition = part.get_content_disposition()

                if filename or disposition == "attachment":
                    attachments.append(
                        IngestedAttachmentPayload(
                            filename=filename or f"attachment-{len(attachments) + 1}",
                            content_type=content_type,
                            content=payload,
                        )
                    )
                    continue

                if content_type == "text/plain" and not body_text:
                    body_text = self._decode_text_part(part, payload)
                elif content_type == "text/html" and body_html is None:
                    body_html = self._decode_text_part(part, payload)
        else:
            payload = message.get_payload(decode=True) or b""
            content_type = message.get_content_type()
            if content_type == "text/html":
                body_html = self._decode_text_part(message, payload)
            else:
                body_text = self._decode_text_part(message, payload)

        if not body_text and body_html:
            body_text = body_html

        return IngestedEmailPayload(
            message_id=message.get("Message-ID") or f"mailhog:{mailhog_id}",
            subject=message.get("Subject") or "(no subject)",
            sender=message.get("From") or "unknown@local",
            recipients=recipients,
            body_text=body_text,
            body_html=body_html,
            sent_at=self._safe_datetime_from_header(message.get("Date")),
            raw_headers=headers,
            attachments=attachments,
        )

    def _fetch_mailhog_emails(self, account_id: str) -> list[IngestedEmailPayload]:
        base_url = self.settings.mailhog_api_base.rstrip("/")

        response = httpx.get(f"{base_url}/api/v2/messages", timeout=15)
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items") if isinstance(payload, dict) else []
        if not isinstance(items, list):
            return []

        emails: list[IngestedEmailPayload] = []
        for item in items:
            if not isinstance(item, dict):
                continue

            mailhog_id = item.get("ID") or item.get("id")
            if not isinstance(mailhog_id, str) or not mailhog_id:
                continue

            download = httpx.get(f"{base_url}/api/v1/messages/{mailhog_id}/download", timeout=15)
            if not download.is_success:
                continue

            email = self._parse_mailhog_raw_message(mailhog_id, download.content)
            if account_id and account_id not in {"default", "all"}:
                if account_id not in email.recipients:
                    continue
            emails.append(email)

        logger.info(
            '{"event":"mailhog_messages_fetched","message_count":%s,"account_id":"%s"}',
            len(emails),
            account_id,
        )

        return emails

    def fetch_emails(self, provider: str, account_id: str) -> list[IngestedEmailPayload]:
        if provider != "mailhog":
            logger.warning(
                '{"event":"unsupported_email_provider","provider":"%s","account_id":"%s"}',
                provider,
                account_id,
            )
            return []

        try:
            return self._fetch_mailhog_emails(account_id)
        except Exception as exc:  # noqa: BLE001
            logger.error('{"event":"mailhog_fetch_failed","error":"%s"}', str(exc))
            return []


class EmailIngestionService:
    def __init__(self, db: Session, storage: AttachmentStorage):
        self.db = db
        self.storage = storage
        self.client = MailhogEmailProviderClient()

    @staticmethod
    def _checksum(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def ingest(self, provider: str, account_id: str) -> dict[str, int]:
        fetched_emails = self.client.fetch_emails(provider=provider, account_id=account_id)
        counters = {
            "emails_fetched": len(fetched_emails),
            "emails_ingested": 0,
            "emails_skipped": 0,
            "attachments_ingested": 0,
            "attachments_skipped": 0,
            "processed_count": 0,
            "attachments_uploaded_count": 0,
        }

        logger.info(
            '{"event":"email_ingestion_started","provider":"%s","account_id":"%s","emails_fetched":%s}',
            provider,
            account_id,
            counters["emails_fetched"],
        )

        for item in fetched_emails:
            existing_email = self.db.query(Email).filter(Email.message_id == item.message_id).first()
            if existing_email:
                counters["emails_skipped"] += 1
                continue

            email = Email(
                message_id=item.message_id,
                subject=item.subject,
                sender=item.sender,
                recipients={"to": item.recipients},
                body_text=item.body_text,
                body_html=item.body_html,
                sent_at=item.sent_at,
                raw_headers=item.raw_headers,
                project_id=None,
            )
            self.db.add(email)
            self.db.flush()
            logger.info(
                '{"event":"email_db_write","email_id":"%s","message_id":"%s","subject":"%s"}',
                str(email.id),
                email.message_id,
                email.subject,
            )

            counters["emails_ingested"] += 1
            counters["processed_count"] += 1

            for attachment in item.attachments:
                checksum = self._checksum(attachment.content)
                existing_attachment = self.db.query(EmailAttachment).filter(EmailAttachment.checksum == checksum).first()
                if existing_attachment:
                    counters["attachments_skipped"] += 1
                    continue

                upload = self.storage.upload(
                    file_bytes=attachment.content,
                    filename=attachment.filename,
                    content_type=attachment.content_type,
                )
                if not upload.url:
                    raise RuntimeError(f"Attachment upload returned empty URL for {attachment.filename}")
                logger.info(
                    '{"event":"attachment_uploaded","filename":"%s","public_id":"%s","url":"%s"}',
                    attachment.filename,
                    upload.public_id,
                    upload.url,
                )

                email_attachment = EmailAttachment(
                    email_id=email.id,
                    filename=attachment.filename,
                    content_type=attachment.content_type,
                    size_bytes=len(attachment.content),
                    cloudinary_public_id=upload.public_id,
                    cloudinary_url=upload.url,
                    checksum=checksum,
                    processing_status="pending",
                )
                self.db.add(email_attachment)
                self.db.flush()
                counters["attachments_ingested"] += 1
                counters["attachments_uploaded_count"] += 1

                logger.info(
                    '{"event":"attachment_db_write","attachment_id":"%s","email_id":"%s","cloudinary_url":"%s"}',
                    str(email_attachment.id),
                    str(email.id),
                    email_attachment.cloudinary_url,
                )

        self.db.commit()
        logger.info('{"event":"email_ingestion_db_commit","provider":"%s","account_id":"%s"}', provider, account_id)
        return counters
