import logging.config
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI
from internal_middleware import (
    build_request_id_middleware,
    build_user_context_middleware,
)

from app.publishers.event_consumer import EventConsumer
from app.routes.pdf import router
from app.utils.logging import LOGGING_CONFIG
from config import settings

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("pdf-service is starting up")
    async_redis_client = aioredis.from_url(settings.redis_url, decode_responses=False)
    app.state.event_consumer = EventConsumer(client=async_redis_client)
    yield
    logger.info("Closing async redis client...")
    await async_redis_client.close()
    await async_redis_client.connection_pool.disconnect()
    logger.info("pdf-service is shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/api/pdf/docs",
        redoc_url="/api/pdf/redoc",
        openapi_url="/api/pdf/openapi.json",
    )

    app.middleware("http")(build_request_id_middleware(logger=logger))
    app.middleware("http")(build_user_context_middleware(logger=logger))

    @app.get("/api/pdf/health")
    async def health_check():
        return {"status": "ok"}

    app.include_router(router)

    return app


app = create_app()
