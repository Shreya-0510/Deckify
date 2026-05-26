import json
import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.jobs import JobRepository

logger = logging.getLogger(__name__)


class JobService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = JobRepository()

    def create(self, job_type: str, input_json: dict, created_by: int = 1):
        return self.repo.create_job(self.db, job_type=job_type, input_json=input_json, created_by=created_by)

    def get(self, job_id: UUID):
        return self.repo.get_job(self.db, job_id)

    def mark_running(self, job_id: UUID):
        job = self.repo.get_job(self.db, job_id)
        if not job:
            return None
        updated = self.repo.update_job(
            self.db,
            job,
            status="processing",
            progress=10,
            started_at=datetime.now(timezone.utc),
            error_text=None,
        )
        logger.info(
            json.dumps(
                {
                    "event": "job_processing_started",
                    "job_id": str(updated.id),
                    "job_type": updated.type,
                    "status": updated.status,
                }
            )
        )
        return updated

    def mark_processing_progress(self, job_id: UUID, progress: int):
        job = self.repo.get_job(self.db, job_id)
        if not job:
            return None

        safe_progress = max(0, min(99, int(progress)))
        updated = self.repo.update_job(
            self.db,
            job,
            status="processing",
            progress=safe_progress,
        )
        logger.info(
            json.dumps(
                {
                    "event": "job_processing_progress",
                    "job_id": str(updated.id),
                    "job_type": updated.type,
                    "status": updated.status,
                    "progress": updated.progress,
                }
            )
        )
        return updated

    def mark_success(self, job_id: UUID, result_json: dict):
        job = self.repo.get_job(self.db, job_id)
        if not job:
            return None
        updated = self.repo.update_job(
            self.db,
            job,
            status="succeeded",
            progress=100,
            result_json=result_json,
            finished_at=datetime.now(timezone.utc),
        )
        logger.info(
            json.dumps(
                {
                    "event": "job_succeeded",
                    "job_id": str(updated.id),
                    "job_type": updated.type,
                    "status": updated.status,
                }
            )
        )
        return updated

    def mark_failed(self, job_id: UUID, error_text: str):
        job = self.repo.get_job(self.db, job_id)
        if not job:
            return None
        updated = self.repo.update_job(
            self.db,
            job,
            status="failed",
            progress=100,
            error_text=error_text,
            finished_at=datetime.now(timezone.utc),
        )
        logger.error(
            json.dumps(
                {
                    "event": "job_failed",
                    "job_id": str(updated.id),
                    "job_type": updated.type,
                    "status": updated.status,
                    "error_text": error_text,
                }
            )
        )
        return updated
