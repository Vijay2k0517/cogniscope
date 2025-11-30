"""
Celery configuration for background tasks.
"""

from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "cogniscope",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)


@celery_app.task(name="process_document")
def process_document_task(document_id: int):
    """
    Background task to process uploaded document.
    """
    from app.services.pdf_processor import PDFProcessor
    from app.services.embedding_service import embedding_service
    
    # Process document
    # Implementation would go here
    pass


@celery_app.task(name="generate_report")
def generate_report_task(project_id: int, report_config: dict):
    """
    Background task to generate literature review report.
    """
    from app.services.report_generator import ReportGenerator
    
    # Generate report
    # Implementation would go here
    pass
