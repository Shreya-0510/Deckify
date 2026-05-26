import logging

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(level=logging.INFO, format="%(message)s")

celery_app = Celery(
    "deckify",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.workers.tasks.deck_tasks",
        "app.workers.tasks.email_tasks",
        "app.workers.tasks.template_tasks",
    ],
)

celery_app.conf.update(
    task_track_started=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)
