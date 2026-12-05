from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.crud.pdf_history import save_pdf_history
from app.publishers import event_publisher
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.schemas.notice import NoticePdfPayload
from app.schemas.tour import TourPdfPayload
from app.service.renderer import render_notice_pdf, render_tour_pdf
from app.service.sanitize import sanitize_payload
from app.utils.exceptions import PermanentError


def _render_payload(
    payload: TourPdfPayload | NoticePdfPayload,
    renderer: Callable[[Any], bytes],
) -> bytes:
    clean_payload = sanitize_payload(payload)
    try:
        return renderer(clean_payload)
    except Exception as exc:
        raise PermanentError(
            message=f"Render failed: {exc}",
            client_message="Could't generate PDF. Make sure the data is correct.",
        ) from exc


def process_message(db: Session, request: TourPdfRequest) -> bool:
    """Очищает данные, генерирует PDF тура и сохраняет его в БД."""
    pdf_bytes = _render_payload(request.payload, render_tour_pdf)
    save_pdf_history(db, request, pdf_bytes)
    return True


def process_notice_message(request: NoticePdfRequest) -> bool:
    """Генерирует памятку и хранит PDF только в Redis-кэше."""
    if event_publisher.get_notice_pdf(request.request_id) is not None:
        return True

    pdf_bytes = _render_payload(request.payload, render_notice_pdf)
    event_publisher.task_ready_with_file(request.request_id, pdf_bytes)
    return True
