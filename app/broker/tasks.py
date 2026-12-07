import logging
from typing import Any

from celery.exceptions import SoftTimeLimitExceeded
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy.exc import OperationalError

from app.broker.handlers import handle_generate_pdf
from app.broker.worker import celery_app
from app.publishers import event_publisher
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.utils.constants import DOWNLOAD_URL, TASK_NAME
from app.utils.exceptions import PermanentError
from config import settings

log = logging.getLogger(__name__)

RETRYABLE_EXCEPTIONS = (
    OperationalError,
    ConnectionError,
    TimeoutError,
    RedisConnectionError,
    RedisTimeoutError,
)


@celery_app.task(
    bind=True, max_retries=3, name=TASK_NAME, soft_time_limit=25, time_limit=30
)
def generate_pdf_task(self: Any, request_data: dict) -> dict:
    request: NoticePdfRequest | TourPdfRequest
    if request_data.get("document_type") == "notice":
        request = NoticePdfRequest.model_validate(request_data)
    else:
        request = TourPdfRequest.model_validate(request_data)
    try:
        event_publisher.task_processing(request.request_id, "Preparing data...")
        event_publisher.task_processing(request.request_id, "Rendering the document...")

        result = handle_generate_pdf(request)

        event_publisher.task_processing(request.request_id, "Finalizing...")
        event_publisher.task_ready(
            request.request_id,
            DOWNLOAD_URL.format(
                url_prefix=settings.url_prefix, request_id=request.request_id
            ),
        )
        return result
    except SoftTimeLimitExceeded:
        log.error("Task time out for %s", request.request_id)
        event_publisher.task_failed(
            request.request_id, "The timeout has been exceeded. Try again later."
        )
        raise

    except RETRYABLE_EXCEPTIONS as exc:
        log.warning("Temporary error: %s, retrying", exc)
        if self.request.retries < self.max_retries:
            event_publisher.task_processing(
                request.request_id,
                f"Retry {self.request.retries + 1}/{self.max_retries}: {exc!s}",
            )
            raise self.retry(countdown=2**self.request.retries)

        log.error("Max retries exceeded for %s", request.request_id)
        event_publisher.task_failed(
            request.request_id, "Service is currently unaviable."
        )
        raise

    except PermanentError as exc:
        log.exception("Task failed")
        event_publisher.task_failed(request.request_id, exc.client_message)
        raise

    except Exception:
        log.exception("Unexpected error")
        event_publisher.task_failed(request.request_id, "Internal server error.")
        raise
