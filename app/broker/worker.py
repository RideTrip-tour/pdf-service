import logging

from celery import Celery
from celery.signals import worker_process_shutdown
from kombu import Exchange, Queue

from config import settings

logging.getLogger("weasyprint").setLevel(logging.WARNING)
logging.getLogger("fontTools").setLevel(logging.WARNING)
logging.getLogger("fontTools.subset").setLevel(logging.WARNING)
logging.getLogger("ForkPoolWorker-4").setLevel(logging.WARNING)
log = logging.getLogger(__name__)

celery_app = Celery(
    "pdf_service_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.broker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    result_expires=3600,
    task_track_started=True,
    task_queues=(Queue("pdf", Exchange("pdf"), routing_key="pdf"),),
    task_default_queue="pdf",
    task_default_exchange="pdf",
    task_default_routing_key="pdf",
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout": 600},
)


@worker_process_shutdown.connect
def shutdown_handler(**kwargs):
    from app.publishers.redis_client import close_redis

    log.info("Celery worker is shutting down, closing Redis connections...")
    close_redis()
