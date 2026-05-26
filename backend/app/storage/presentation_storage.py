from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

import cloudinary
import cloudinary.uploader

from app.core.config import get_settings


@dataclass
class StoredPresentationAsset:
    storage_backend: str
    file_url: str | None
    file_path: str | None
    public_id: str | None = None


class PresentationStorageBackend:
    def upload_template(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        raise NotImplementedError

    def upload_generated_deck(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        raise NotImplementedError

    def delete_template(self, asset: StoredPresentationAsset) -> None:
        raise NotImplementedError


class LocalPresentationStorage(PresentationStorageBackend):
    def __init__(self):
        settings = get_settings()
        self.template_root = Path(settings.template_upload_root)
        self.deck_root = Path(settings.storage_root) / "decks"
        self.template_root.mkdir(parents=True, exist_ok=True)
        self.deck_root.mkdir(parents=True, exist_ok=True)

    def upload_template(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        suffix = Path(filename).suffix.lower() or ".pptx"
        target_name = f"{uuid.uuid4().hex}_{Path(filename).stem}{suffix}"
        target = self.template_root / target_name
        target.write_bytes(file_bytes)
        return StoredPresentationAsset(
            storage_backend="local",
            file_url=f"/uploads/templates/{target_name}",
            file_path=str(target),
            public_id=None,
        )

    def upload_generated_deck(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        target_name = filename if filename.endswith(".pptx") else f"{filename}.pptx"
        target = self.deck_root / target_name
        target.write_bytes(file_bytes)
        return StoredPresentationAsset(
            storage_backend="local",
            file_url=f"/storage/decks/{target_name}",
            file_path=str(target),
            public_id=None,
        )

    def delete_template(self, asset: StoredPresentationAsset) -> None:
        if asset.file_path:
            Path(asset.file_path).unlink(missing_ok=True)


class CloudinaryPresentationStorage(PresentationStorageBackend):
    def __init__(self):
        settings = get_settings()
        cloudinary.config(
            cloud_name=settings.cloudinary_cloud_name,
            api_key=settings.cloudinary_api_key,
            api_secret=settings.cloudinary_api_secret,
            secure=True,
        )

    def _upload_raw(self, file_bytes: bytes, filename: str, folder: str) -> StoredPresentationAsset:
        public_id = f"deckify/{folder}/{uuid.uuid4().hex}_{Path(filename).stem}"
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
        return StoredPresentationAsset(
            storage_backend="cloudinary",
            file_url=response.get("secure_url"),
            file_path=response.get("public_id"),
            public_id=response.get("public_id"),
        )

    def upload_template(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        return self._upload_raw(file_bytes=file_bytes, filename=filename, folder="templates")

    def upload_generated_deck(self, file_bytes: bytes, filename: str, content_type: str) -> StoredPresentationAsset:
        return self._upload_raw(file_bytes=file_bytes, filename=filename, folder="decks")

    def delete_template(self, asset: StoredPresentationAsset) -> None:
        public_id = asset.public_id or asset.file_path
        if public_id:
            cloudinary.uploader.destroy(public_id=public_id, resource_type="raw", invalidate=True)


def get_presentation_storage() -> PresentationStorageBackend:
    settings = get_settings()
    backend_value = settings.asset_storage_backend or settings.template_storage_backend
    backend = backend_value.lower().strip()
    if backend == "cloudinary" and settings.cloudinary_cloud_name and settings.cloudinary_api_key and settings.cloudinary_api_secret:
        return CloudinaryPresentationStorage()
    return LocalPresentationStorage()