import logging

from task_publisher import CeleryConnector

from app.broker.worker import celery_app
from app.publishers.connectors import RedisEventConnector
from app.publishers.event_publisher import EventPublisher
from app.publishers.redis_client import sync_redis_client
from app.publishers.task_publisher import PdfTaskPublisher

log = logging.getLogger(__name__)

celery_connector = CeleryConnector(producer=celery_app, require_request_id=True)
task_publisher = PdfTaskPublisher(connector=celery_connector)


redis_event_connector = RedisEventConnector(client=sync_redis_client)
event_publisher = EventPublisher(connector=redis_event_connector)
