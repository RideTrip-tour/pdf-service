import logging

from app.broker.worker import celery_app
from app.publishers.connectors import CeleryConnector, RedisEventConnector
from app.publishers.event_publisher import EventPublisher
from app.publishers.redis_client import sync_redis_client
from app.publishers.task_publisher import TaskPublisher

log = logging.getLogger(__name__)

celery_connector = CeleryConnector(producer=celery_app)
task_publisher = TaskPublisher(connector=celery_connector)


redis_event_connector = RedisEventConnector(client=sync_redis_client)
event_publisher = EventPublisher(connector=redis_event_connector)
