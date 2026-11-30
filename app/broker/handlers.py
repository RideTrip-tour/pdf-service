import logging

from app.crud.pdf_history import check_pdf_exists
from app.db.database import SessionLocal
from app.schemas.contracts import PdfRequest
from app.schemas.enum import TaskStatus
from app.service.save import process_message

log = logging.getLogger(__name__)


def handle_generate_pdf(request: PdfRequest) -> dict:
    with SessionLocal() as db:
        existing_pdf = check_pdf_exists(db, request.request_id)
        if existing_pdf:
            log.info(
                "PDF with request_id: %s already exists, skipping",
                request.request_id,
            )
            return {"status": TaskStatus.READY, "request_id": request.request_id}
        else:
            process_message(db, request)
            log.info(
                "Successfuly saved message with request_id: %s",
                request.request_id,
            )
            return {"status": TaskStatus.READY, "request_id": request.request_id}
