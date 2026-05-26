from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

import cloudinary
import cloudinary.uploader

from app.core.config import get_settings


@dataclass
class TemplateUploadResult:
    storage_backend: str
    file_url: str | None
    file_path: str | None
    public_id: str | None = None


class TemplateStorage:
    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> TemplateUploadResult:
        raise NotImplementedError

    def delete(self, template: TemplateUploadResult) -> None:
        raise NotImplementedError


class LocalTemplateStorage(TemplateStorage):
    def __init__(self):
        settings = get_settings()
        self.root = Path(settings.template_upload_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> TemplateUploadResult:
        suffix = Path(filename).suffix.lower() or ".pptx"
        target_name = f"{uuid.uuid4().hex}_{Path(filename).stem}{suffix}"
        target = self.root / target_name
        target.write_bytes(file_bytes)

        return TemplateUploadResult(
            storage_backend="local",
            file_url=f"/uploads/templates/{target_name}",
            file_path=str(target),
            public_id=None,
        )

    def delete(self, template: TemplateUploadResult) -> None:
        if template.file_path:
            Path(template.file_path).unlink(missing_ok=True)


class CloudinaryTemplateStorage(TemplateStorage):
    def __init__(self):
        settings = get_settings()
        cloudinary.config(
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
            secure=True,
        )

    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> TemplateUploadResult:
        public_id = f"deckify/templates/{uuid.uuid4().hex}_{Path(filename).stem}"
        response = cloudinary.uploader.upload(
            file=file_bytes,
            public_id=public_id,
            resource_type="raw",
            format="pptx",
            use_filename=False,
            unique_filename=False,
            overwrite=False,
            filename_override=filename,
        )

        return TemplateUploadResult(
            storage_backend="cloudinary",
            file_url=response.get("secure_url"),
            file_path=response.get("public_id"),
            public_id=response.get("public_id"),
        )

    def delete(self, template: TemplateUploadResult) -> None:
        if template.public_id:
            cloudinary.uploader.destroy(public_id=template.public_id, resource_type="raw", invalidate=True)


def get_template_storage(backend_override: str | None = None) -> TemplateStorage:
    settings = get_settings()
    backend = (backend_override or settings.template_storage_backend).lower().strip()

    if backend == "cloudinary" and settings.cloudinary_cloud_name and settings.cloudinary_api_key and settings.cloudinary_api_secret:
        return CloudinaryTemplateStorage()

    return LocalTemplateStorage()