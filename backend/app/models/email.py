import uuid

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Email(Base):
    __tablename__ = "emails"
    __table_args__ = (
        Index("ix_emails_sent_at", "sent_at"),
        Index("ix_emails_project_id", "project_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(512), nullable=False)
    sender: Mapped[str] = mapped_column(String(320), nullable=False)
    recipients: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True)
    raw_headers: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)