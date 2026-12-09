import json
import logging

import redis

from app.utils.constants import NOTICE_CHANNEL, PDF_TTL, TOUR_CHANNEL

logger = logging.getLogger(__name__)


class RedisEventConnector:
    def __init__(self, client: redis.Redis):
        self._client = client

    def publish_event(self, request_id: str, payload: dict, ttl: int = PDF_TTL):
        self._client.set(
            TOUR_CHANNEL.format(request_id=request_id),
            json.dumps(payload).encode("utf-8"),
            ex=ttl,
        )

    def publish_file(self, request_id: str, pdf_bytes: bytes, ttl: int = PDF_TTL):
        self._client.set(
            NOTICE_CHANNEL.format(request_id=request_id), pdf_bytes, ex=ttl
        )

    def get_notice_pdf(self, request_id: str):
        cache_key = NOTICE_CHANNEL.format(request_id=request_id)
        pdf_bytes = self._client.get(cache_key)
        return pdf_bytes
