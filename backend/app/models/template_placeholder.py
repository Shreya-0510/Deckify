from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TemplatePlaceholder(Base):
    __tablename__ = "template_placeholders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    template_slide_id: Mapped[int] = mapped_column(ForeignKey("template_slides.id"), nullable=False, index=True)
    shape_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    shape_index: Mapped[int] = mapped_column(Integer, nullable=False)
    placeholder_key: Mapped[str] = mapped_column(String(255), nullable=False)
    placeholder_type: Mapped[str] = mapped_column(String(32), nullable=False)
    placeholder_role: Mapped[str] = mapped_column(String(32), nullable=False, default="body_text", server_default="body_text")
    semantic_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    source_hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    chart_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    series_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    axes_expectation: Mapped[str | None] = mapped_column(String(64), nullable=True)
    table_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    table_columns: Mapped[int | None] = mapped_column(Integer, nullable=True)
    table_has_header: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    x: Mapped[int] = mapped_column(BigInteger, nullable=False)
    y: Mapped[int] = mapped_column(BigInteger, nullable=False)
    width: Mapped[int] = mapped_column(BigInteger, nullable=False)
    height: Mapped[int] = mapped_column(BigInteger, nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)