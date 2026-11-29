from app.publishers.connectors import RedisEventConnector
from app.utils.decorators import safe_publish


class EventPublisher:
    def __init__(self, connector: RedisEventConnector):
        self._connector = connector

    @safe_publish
    def task_ready(self, request_id: str, url: str):
        self._connector.publish_event(
            request_id=request_id,
            payload={"request_id": request_id, "status": "ready", "url": url},
        )

    @safe_publish
    def task_failed(self, request_id: str, reason: str):
        self._connector.publish_event(
            request_id=request_id,
            payload={"request_id": request_id, "status": "failed", "reason": reason},
        )

    @safe_publish
    def task_processing(self, request_id: str, reason: str):
        self._connector.publish_event(
            request_id=request_id,
            payload={
                "request_id": request_id,
                "status": "processing",
                "reason": reason,
            },
        )
