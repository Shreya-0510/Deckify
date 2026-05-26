from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TemplateSlide(Base):
    __tablename__ = "template_slides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("templates.id"), nullable=False, index=True)
    slide_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    title_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    slide_type: Mapped[str] = mapped_column(String(64), nullable=False, default="CUSTOM", server_default="CUSTOM")
    type_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    type_candidates: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    intent: Mapped[str] = mapped_column(String(64), nullable=False, default="overview", server_default="overview")
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)