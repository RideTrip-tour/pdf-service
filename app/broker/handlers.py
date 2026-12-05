import logging

from app.crud.pdf_history import check_pdf_exists
from app.db.database import SessionLocal
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.schemas.enum import TaskStatus
from app.service.save import process_message, process_notice_message

log = logging.getLogger(__name__)


def handle_generate_pdf(request: TourPdfRequest | NoticePdfRequest) -> dict:
    if isinstance(request, NoticePdfRequest):
        process_notice_message(request)
        log.info("Successfully cached notice with request_id: %s", request.request_id)
        return {"status": TaskStatus.READY, "request_id": request.request_id}

    with SessionLocal() as db:
        existing_pdf = check_pdf_exists(db, request.request_id)
        if existing_pdf:
            log.info(
                "PDF with request_id: %s already exists, skipping",
                request.request_id,
            )
            return {"status": TaskStatus.READY, "request_id": request.request_id}
        process_message(db, request)
        log.info("Successfully saved message with request_id: %s", request.request_id)
        return {"status": TaskStatus.READY, "request_id": request.request_id}
