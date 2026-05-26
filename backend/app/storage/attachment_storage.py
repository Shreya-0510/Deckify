from __future__ import annotations

import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import cloudinary
import cloudinary.uploader
from cloudinary.utils import cloudinary_url

from app.core.config import get_settings


@dataclass
class UploadResult:
    public_id: str
    url: str


class AttachmentStorage:
    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> UploadResult:
        raise NotImplementedError

    def delete(self, public_id: str) -> None:
        raise NotImplementedError

    def get_download_url(self, public_id: str, *, as_attachment: bool = True) -> str:
        raise NotImplementedError

    def get_preview_url(self, public_id: str) -> str:
        return self.get_download_url(public_id, as_attachment=False)

    def create_preview_asset(self, public_id: str, content_type: str) -> str:
        return self.get_preview_url(public_id)


class CloudinaryStorage(AttachmentStorage):
    def __init__(self):
        settings = get_settings()
        cloudinary.config(
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
            secure=True,
        )

    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> UploadResult:
        ext = Path(filename).suffix.lstrip(".") or "bin"
        public_id = f"deckify/attachments/{uuid.uuid4().hex}_{Path(filename).stem}"

        response = cloudinary.uploader.upload(
            file=file_bytes,
            public_id=public_id,
            resource_type="auto",
            format=ext,
            use_filename=False,
            unique_filename=False,
            overwrite=False,
            filename_override=filename,
        )

        return UploadResult(
            public_id=response["public_id"],
            url=response["secure_url"],
        )

    def delete(self, public_id: str) -> None:
        cloudinary.uploader.destroy(public_id=public_id, resource_type="raw", invalidate=True)
        cloudinary.uploader.destroy(public_id=public_id, resource_type="image", invalidate=True)

    def get_download_url(self, public_id: str, *, as_attachment: bool = True) -> str:
        resource_type = "raw"
        options = {
            "resource_type": resource_type,
            "secure": True,
            "sign_url": True,
            "expires_at": int(time.time()) + 600,
        }

        if as_attachment:
            options["flags"] = "attachment"

        url, _ = cloudinary_url(public_id, **options)
        return url

    def get_preview_url(self, public_id: str) -> str:
        image_url, _ = cloudinary_url(
            public_id,
            resource_type="image",
            secure=True,
            sign_url=True,
            expires_at=int(time.time()) + 600,
            transformation=[{"fetch_format": "auto", "quality": "auto"}],
        )

        return image_url

    def create_preview_asset(self, public_id: str, content_type: str) -> str:
        if content_type.startswith("image/"):
            return self.get_preview_url(public_id)

        if content_type == "application/pdf":
            source_url, _ = cloudinary_url(
                public_id,
                resource_type="image",
                secure=True,
                transformation=[{"page": 1, "fetch_format": "jpg", "quality": "auto"}],
            )
            derived_public_id = f"{public_id}_preview"
            response = cloudinary.uploader.upload(
                source_url,
                public_id=derived_public_id,
                overwrite=True,
                resource_type="image",
            )
            return response["secure_url"]

        return self.get_preview_url(public_id)


class LocalDiskStorage(AttachmentStorage):
    def __init__(self):
        settings = get_settings()
        self.root = Path(settings.storage_root) / "attachments"
        self.root.mkdir(parents=True, exist_ok=True)

    def upload(self, file_bytes: bytes, filename: str, content_type: str) -> UploadResult:
        ext = Path(filename).suffix or ".bin"
        public_id = f"local/{uuid.uuid4().hex}"
        target = self.root / f"{public_id.replace('/', '_')}{ext}"
        target.write_bytes(file_bytes)
        return UploadResult(public_id=public_id, url=f"file://{target}")

    def delete(self, public_id: str) -> None:
        prefix = public_id.replace("/", "_")
        for path in self.root.glob(f"{prefix}*"):
            path.unlink(missing_ok=True)

    def get_download_url(self, public_id: str, *, as_attachment: bool = True) -> str:
        prefix = public_id.replace("/", "_")
        matches = list(self.root.glob(f"{prefix}*"))
        if not matches:
            raise FileNotFoundError(public_id)
        return f"file://{matches[0]}"

    def create_preview_asset(self, public_id: str, content_type: str) -> str:
        return self.get_download_url(public_id, as_attachment=False)


def get_attachment_storage() -> AttachmentStorage:
    settings = get_settings()
    backend = settings.attachment_storage_backend.lower().strip()

    if backend == "local":
        return LocalDiskStorage()

    if not settings.cloudinary_cloud_name or not settings.cloudinary_api_key or not settings.cloudinary_api_secret:
        return LocalDiskStorage()

    return CloudinaryStorage()
