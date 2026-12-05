import logging

import redis

from config import settings

log = logging.getLogger(__name__)

sync_redis_client = redis.from_url(settings.redis_url, decode_responses=False)


def close_redis():
    try:
        log.info("Closing sync redis client...")
        sync_redis_client.close()
        sync_redis_client.connection_pool.disconnect()
    except Exception:
        log.exception("Failed to close sync redis client")
