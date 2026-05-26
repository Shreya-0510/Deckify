import logging

from app.core.db import SessionLocal
import app.models  # noqa: F401
from app.models.template import Template
from app.services.template_inference_service import InferenceCancelled, TemplateInferenceService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.workers.tasks.template_tasks.infer_template_schema")
def infer_template_schema(self, template_id: int):
    db = SessionLocal()
    service = TemplateInferenceService(db)
    try:
        template = db.get(Template, template_id)
        if not template:
            return {"template_id": template_id, "status": "missing"}

        if template.deleted_at is not None:
            return {"template_id": template_id, "status": "deleted"}

        template.status = "INFERRING"
        template.inference_error = None
        db.add(template)
        db.commit()
        db.refresh(template)

        stats = service.infer(template)

        template = db.get(Template, template_id)
        if template and template.deleted_at is None:
            template.status = "READY"
            template.inference_error = None
            db.add(template)
            db.commit()

        return {
            "template_id": template_id,
            "status": "ready",
            "slide_count": stats.slide_count,
            "placeholder_count": stats.placeholder_count,
        }
    except InferenceCancelled:
        db.rollback()
        service._cleanup_template_rows(template_id)
        db.commit()

        template = db.get(Template, template_id)
        if template and template.deleted_at is None:
            template.status = "FAILED"
            template.inference_error = "Inference aborted"
            db.add(template)
            db.commit()
        return {"template_id": template_id, "status": "aborted"}
    except Exception as error:
        db.rollback()
        template = db.get(Template, template_id)
        if template and template.deleted_at is None:
            template.status = "FAILED"
            template.inference_error = str(error)
            db.add(template)
            db.commit()
        logger.exception("Template inference failed for template_id=%s", template_id)
        raise
    finally:
        db.close()