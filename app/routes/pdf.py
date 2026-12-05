import json
import logging
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from app.publishers import event_publisher, task_publisher
from app.routes.dependencies import AnonymDep, PDFServiceDep, UserDep
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.schemas.enum import TaskStatus
from app.utils.constants import DOWNLOAD_URL
from config import settings

router = APIRouter(prefix="/api/pdf", tags=["pdf"])
log = logging.getLogger(__name__)


@router.post("/generate_tour", status_code=202)
async def generate_pdf(
    request: TourPdfRequest,
    user_id: AnonymDep,
):
    request.user_id = user_id
    result = await task_publisher.generate_tour_pdf(request)
    return {
        "request_id": result.request_id,
        "status": TaskStatus.PENDING,
    }


@router.post("/generate_notice", status_code=202)
async def generate_notice(request: NoticePdfRequest):
    result = await task_publisher.generate_notice_pdf(request)
    return {
        "request_id": result.request_id,
        "status": TaskStatus.PENDING,
    }


@router.get("/status_pdf/{request_id}")
async def get_status(
    service: PDFServiceDep, request_id: str, request: Request
):
    url = DOWNLOAD_URL.format(url_prefix=settings.url_prefix, request_id=request_id)

    pdf_from_db = service.get_pdf_without_bytes(request_id)
    if pdf_from_db:
        return {"request_id": request_id, "status": TaskStatus.READY, "url": url}

    consumer = request.app.state.event_consumer
    redis_status = await consumer.get_current_status(request_id)
    if redis_status:
        if redis_status.get("status") == TaskStatus.READY:
            return {
                "request_id": request_id,
                "status": TaskStatus.READY,
                "url": redis_status.get("url", url),
            }
        return {
            "request_id": request_id,
            "status": redis_status.get("status", "processing"),
            "reason": redis_status.get("reason"),
        }
    return {
        "request_id": request_id,
        "status": TaskStatus.PENDING,
        "message": "Задача в очереди или не найдена",
    }


@router.get("/events/{request_id}")
async def pdf_events(request_id: str, request: Request):
    """SSE-поток для ожидания результата генерации PDF.
    Открывается сразу после отправки заявки на генерацию.
    Сервер опрашивает Redis-кэш по ключу task_updates:{request_id}
    до 30 раз с интервалом 1 секунда."""

    async def event_generator():
        consumer = request.app.state.event_consumer
        async for result in consumer.wait_for_result(request_id):
            yield f"data: {json.dumps(result)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Encoding": "identity",
        },
    )


@router.get("/download/{request_id}")
async def download_pdf(service: PDFServiceDep, request_id: str, request: Request):
    consumer = request.app.state.event_consumer
    try:
        file_bytes = await consumer.get_notice_pdf(request_id)
    except RedisError:
        log.warning("Redis unavailable while looking up notice %s", request_id)
        file_bytes = None  # remove

    if file_bytes is not None:
        filename = f"notice_{request_id}.pdf"
    else:
        file_bytes = service.download_pdf(request_id)
        filename = f"tour_{request_id}.pdf"
    return Response(
        content=file_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/history")
def get_history(
    service: PDFServiceDep,
    user_id: UserDep,
    from_place: str | None = None,
    to_place: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    activity: str | None = None,
):
    return service.get_history(
        user_id,
        from_place=from_place,
        to_place=to_place,
        date_from=date_from,
        date_to=date_to,
        activity=activity,
    )
