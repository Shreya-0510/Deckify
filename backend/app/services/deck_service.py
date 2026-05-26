import json
import logging

from app.services.job_service import JobService
from app.workers.tasks.deck_tasks import process_deck_job

logger = logging.getLogger(__name__)


class DeckService:
    def __init__(self, job_service: JobService):
        self.job_service = job_service

    def enqueue_deck_generation(self, payload: dict, user_id: int = 1):
        job = self.job_service.create(job_type="deck_generation", input_json=payload, created_by=user_id)
        logger.info(
            json.dumps(
                {
                    "event": "job_created",
                    "job_id": str(job.id),
                    "job_type": job.type,
                    "status": job.status,
                }
            )
        )
        process_deck_job.delay(str(job.id))
        return job
