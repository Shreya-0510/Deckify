import logging
import os
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.auth import router as auth_router
from app.api.v1.deck import compat_decks_router as decks_compat_router
from app.api.v1.deck import compat_router as deck_compat_router
from app.api.v1.deck import v1_decks_router as decks_v1_router
from app.api.v1.deck import v1_router as deck_v1_router
from app.api.v1.emails import attachments_router as attachments_router
from app.api.v1.emails import router as emails_router
from app.api.v1.health import router as health_router
from app.api.v1.jobs import compat_router as jobs_compat_router
from app.api.v1.jobs import v1_router as jobs_v1_router
from app.api.v1.projects import router as projects_router
from app.api.v1.templates import router as templates_router
from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.email import Email  # noqa: F401
from app.models.email_attachment import EmailAttachment  # noqa: F401
from app.models.job import Job  # noqa: F401
from app.models.project import Project  # noqa: F401
from app.models.template_placeholder import TemplatePlaceholder  # noqa: F401
from app.models.template_slide import TemplateSlide  # noqa: F401
from app.models.template import Template  # noqa: F401
from app.models.user import User  # noqa: F401

settings = get_settings()
app = FastAPI(title=settings.app_name)

logging.basicConfig(level=logging.INFO, format="%(message)s")

os.makedirs(settings.storage_root, exist_ok=True)
os.makedirs(settings.template_upload_root, exist_ok=True)


def _seed_local_users(db: Session):
    seed_users = [
        {"email": "admin@deckify.local", "password": "Password123!", "role": "admin"},
        {"email": "user@deckify.local", "password": "Password123!", "role": "user"},
    ]

    for item in seed_users:
        user = db.query(User).filter(User.email == item["email"]).first()
        if user:
            changed = False
            if user.role != item["role"]:
                user.role = item["role"]
                changed = True
            if not user.password_hash:
                user.password_hash = hash_password(item["password"])
                user.provider = "local"
                changed = True
            if changed:
                db.add(user)
            continue

        user = User(
            email=item["email"],
            password_hash=hash_password(item["password"]),
            role=item["role"],
            provider="local",
        )
        db.add(user)

    db.commit()


def _seed_mock_email_data(db: Session):
    if db.query(Email).count() > 0:
        return

    now = datetime.now(timezone.utc)
    email_1 = Email(
        message_id="seed-msg-001",
        subject="Seed Revenue Update",
        sender="finance@example.com",
        recipients={"to": ["exec@example.com"]},
        body_text="Revenue update attached for review.",
        body_html="<p>Revenue update attached for review.</p>",
        sent_at=now - timedelta(days=3),
        raw_headers={"x-seed": "true"},
        project_id=None,
    )
    email_2 = Email(
        message_id="seed-msg-002",
        subject="Seed Campaign Snapshot",
        sender="marketing@example.com",
        recipients={"to": ["exec@example.com"]},
        body_text="Campaign snapshot and creatives attached.",
        body_html="<p>Campaign snapshot and creatives attached.</p>",
        sent_at=now - timedelta(days=1),
        raw_headers={"x-seed": "true"},
        project_id=None,
    )
    db.add(email_1)
    db.add(email_2)
    db.flush()

    seed_attachments = [
        EmailAttachment(
            email_id=email_1.id,
            filename="seed-revenue.csv",
            content_type="text/csv",
            size_bytes=64,
            cloudinary_public_id="seed/seed-revenue-csv",
            cloudinary_url="https://res.cloudinary.com/demo/raw/upload/sample.txt",
            checksum="seed-checksum-001",
            extracted_text="region,revenue | north,120000 | south,98000",
            extracted_json={"columns": ["region", "revenue"], "rows": [{"region": "north", "revenue": 120000}]},
            preview_image_url=None,
            processing_status="processed",
        ),
        EmailAttachment(
            email_id=email_2.id,
            filename="seed-creative.png",
            content_type="image/png",
            size_bytes=128,
            cloudinary_public_id="seed/seed-creative-png",
            cloudinary_url="https://res.cloudinary.com/demo/image/upload/sample.jpg",
            checksum="seed-checksum-002",
            extracted_text=None,
            extracted_json=None,
            preview_image_url="https://res.cloudinary.com/demo/image/upload/sample.jpg",
            processing_status="processed",
        ),
    ]
    for attachment in seed_attachments:
        db.add(attachment)

    db.commit()


def _ensure_user_role_column():
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(16) DEFAULT 'user'")
        )
        connection.execute(text("UPDATE users SET role = 'user' WHERE role IS NULL"))
        connection.execute(text("ALTER TABLE users ALTER COLUMN role SET NOT NULL"))


def _ensure_template_lifecycle_columns():
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE templates ADD COLUMN IF NOT EXISTS status VARCHAR(32) DEFAULT 'UPLOADING'")
        )
        connection.execute(
            text("ALTER TABLE templates ADD COLUMN IF NOT EXISTS inference_task_id VARCHAR(128)")
        )
        connection.execute(
            text("ALTER TABLE templates ADD COLUMN IF NOT EXISTS inference_error TEXT")
        )
        connection.execute(
            text("ALTER TABLE templates ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ")
        )
        connection.execute(text("UPDATE templates SET status = 'READY' WHERE status IS NULL"))
        connection.execute(
            text(
                "UPDATE templates SET status = 'READY' "
                "WHERE status = 'UPLOADING' AND inference_task_id IS NULL"
            )
        )
        connection.execute(text("ALTER TABLE templates ALTER COLUMN status SET NOT NULL"))


def _ensure_template_inference_schema_columns():
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE template_slides ADD COLUMN IF NOT EXISTS slide_type VARCHAR(64) DEFAULT 'CUSTOM'")
        )
        connection.execute(
            text("ALTER TABLE template_slides ADD COLUMN IF NOT EXISTS title_confidence DOUBLE PRECISION DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE template_slides ADD COLUMN IF NOT EXISTS type_confidence DOUBLE PRECISION DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE template_slides ADD COLUMN IF NOT EXISTS type_candidates JSON")
        )
        connection.execute(
            text("UPDATE template_slides SET slide_type = 'CUSTOM' WHERE slide_type IS NULL")
        )
        connection.execute(
            text("UPDATE template_slides SET title_confidence = 0 WHERE title_confidence IS NULL")
        )
        connection.execute(
            text("UPDATE template_slides SET type_confidence = 0 WHERE type_confidence IS NULL")
        )
        connection.execute(
            text("ALTER TABLE template_slides ALTER COLUMN slide_type SET NOT NULL")
        )
        connection.execute(
            text("ALTER TABLE template_slides ALTER COLUMN title_confidence SET NOT NULL")
        )
        connection.execute(
            text("ALTER TABLE template_slides ALTER COLUMN type_confidence SET NOT NULL")
        )

        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS placeholder_role VARCHAR(32) DEFAULT 'body_text'")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS semantic_role VARCHAR(64)")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS role_confidence DOUBLE PRECISION DEFAULT 0")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS source_hint TEXT")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS chart_type VARCHAR(64)")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS series_count INTEGER")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS axes_expectation VARCHAR(64)")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS table_rows INTEGER")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS table_columns INTEGER")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ADD COLUMN IF NOT EXISTS table_has_header BOOLEAN")
        )
        connection.execute(
            text("UPDATE template_placeholders SET placeholder_role = 'body_text' WHERE placeholder_role IS NULL")
        )
        connection.execute(
            text("UPDATE template_placeholders SET role_confidence = 0 WHERE role_confidence IS NULL")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ALTER COLUMN placeholder_role SET NOT NULL")
        )
        connection.execute(
            text("ALTER TABLE template_placeholders ALTER COLUMN role_confidence SET NOT NULL")
        )


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    _ensure_user_role_column()
    _ensure_template_lifecycle_columns()
    _ensure_template_inference_schema_columns()
    db = SessionLocal()
    try:
        _seed_local_users(db)
        _seed_mock_email_data(db)
    finally:
        db.close()


app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(deck_v1_router, prefix="/api/v1")
app.include_router(decks_v1_router, prefix="/api/v1")
app.include_router(jobs_v1_router, prefix="/api/v1")
app.include_router(projects_router, prefix="/api/v1")
app.include_router(templates_router, prefix="/api/v1")
app.include_router(emails_router, prefix="/api/v1")
app.include_router(attachments_router, prefix="/api/v1")

app.include_router(deck_compat_router, prefix="/api")
app.include_router(decks_compat_router, prefix="/api")
app.include_router(jobs_compat_router, prefix="/api")

app.mount("/storage", StaticFiles(directory=settings.storage_root), name="storage")
uploads_root = os.path.dirname(settings.template_upload_root.rstrip("/\\"))
app.mount("/uploads", StaticFiles(directory=uploads_root), name="uploads")
