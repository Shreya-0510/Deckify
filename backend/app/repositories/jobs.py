from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.job import Job


class JobRepository:
    @staticmethod
    def create_job(db: Session, job_type: str, input_json: dict, created_by: int = 1) -> Job:
        job = Job(
            type=job_type,
            status="queued",
            progress=0,
            input_json=input_json,
            created_by=created_by,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    @staticmethod
    def get_job(db: Session, job_id: UUID) -> Job | None:
        return db.get(Job, job_id)

    @staticmethod
    def update_job(
        db: Session,
        job: Job,
        *,
        status: str | None = None,
        progress: int | None = None,
        result_json: dict | None = None,
        error_text: str | None = None,
        started_at: datetime | None = None,
        finished_at: datetime | None = None,
    ) -> Job:
        if status is not None:
            job.status = status
        if progress is not None:
            job.progress = progress
        if result_json is not None:
            job.result_json = result_json
        if error_text is not None:
            job.error_text = error_text
        if started_at is not None:
            job.started_at = started_at
        if finished_at is not None:
            job.finished_at = finished_at

        job.updated_at = datetime.now(timezone.utc)
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
