import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.broker.handlers import handle_generate_pdf
from app.publishers.connectors import PublishResult, RedisEventConnector
from app.publishers.event_publisher import EventPublisher
from app.publishers.task_publisher import TaskPublisher
from app.routes.pdf import router
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.schemas.notice import NoticePdfPayload
from app.schemas.tour import Route, TourPdfPayload
from app.service.renderer import render_notice_pdf
from app.service.save import RENDERERS, process_notice_message, render_pdf
from app.utils.exceptions import PermanentError


def notice_payload() -> NoticePdfPayload:
    return NoticePdfPayload(
        documents_money={"passport": True},
        aidKit_protection={},
        technic={"phone": True},
        clothes={},
        equipment={},
        lifehacks={},
    )


def test_render_notice_pdf_returns_pdf_bytes():
    pdf_bytes = render_notice_pdf(notice_payload())
    assert pdf_bytes.startswith(b"%PDF")


def test_notice_pdf_round_trips_through_event_publisher():
    client = MagicMock()
    client.get.return_value = b"%PDF-1.4"
    publisher = EventPublisher(RedisEventConnector(client))

    publisher.task_ready_with_file("notice-1", b"%PDF-1.4")

    client.set.assert_called_once_with("notice_pdf:notice-1", b"%PDF-1.4", ex=3600)
    assert publisher.get_notice_pdf("notice-1") == b"%PDF-1.4"


def test_tour_task_publisher_adds_document_type():
    connector = MagicMock()
    connector.publish = AsyncMock(
        return_value=PublishResult(task_id="task-1", request_id="tour-1")
    )
    publisher = TaskPublisher(connector)

    request = TourPdfRequest(
        request_id="tour-1",
        payload={"route": {"from_place": "A", "to_place": "B"}},
    )
    asyncio.run(publisher.generate_tour_pdf(request))

    connector.publish.assert_awaited_once_with(
        queue="pdf",
        task_name="pdf.generate_pdf",
        kwargs={
            "request_data": {
                "request_id": "tour-1",
                "user_id": None,
                "payload": {
                    "route": {"from_place": "A", "to_place": "B"},
                    "dates": None,
                    "activity": None,
                    "accommodation": None,
                    "transfer": None,
                    "travelers": None,
                    "additional_options": None,
                    "price": None,
                },
                "document_type": "tour",
            }
        },
    )


def test_notice_task_publisher_adds_document_type():
    connector = MagicMock()
    connector.publish = AsyncMock(
        return_value=PublishResult(task_id="task-1", request_id="notice-1")
    )
    publisher = TaskPublisher(connector)
    request = NoticePdfRequest(request_id="notice-1", payload=notice_payload())

    asyncio.run(publisher.generate_notice_pdf(request))

    sent_request = connector.publish.await_args.kwargs["kwargs"]["request_data"]
    assert sent_request["document_type"] == "notice"
    assert sent_request["request_id"] == "notice-1"
    assert sent_request["payload"]["documents_money"]["passport"] is True


def test_notice_handler_does_not_open_database(monkeypatch):
    request = NoticePdfRequest(request_id="notice-1", payload=notice_payload())
    process_notice = MagicMock()
    monkeypatch.setattr("app.broker.handlers.process_notice_message", process_notice)
    monkeypatch.setattr(
        "app.broker.handlers.SessionLocal",
        MagicMock(side_effect=AssertionError("notice must not access the database")),
    )

    result = handle_generate_pdf(request)

    assert result == {"status": "ready", "request_id": "notice-1"}
    process_notice.assert_called_once_with(request)


def test_generate_notice_endpoint_enqueues_job(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    generate_notice = AsyncMock(return_value=MagicMock(request_id="notice-1"))
    monkeypatch.setattr(
        "app.routes.pdf.task_publisher.generate_notice_pdf", generate_notice
    )

    response = TestClient(app).post(
        "/api/pdf/generate_notice",
        json={"request_id": "notice-1", "payload": notice_payload().model_dump()},
    )

    assert response.status_code == 202
    assert response.json() == {"request_id": "notice-1", "status": "pending"}
    generate_notice.assert_awaited_once()


@pytest.mark.parametrize(
    ("payload", "payload_type"),
    [
        (notice_payload(), NoticePdfPayload),
        (TourPdfPayload(route=Route(from_place="A", to_place="B")), TourPdfPayload),
    ],
)
def test_render_pdf_dispatches_by_payload_type(monkeypatch, payload, payload_type):
    clean_payload = object()
    renderer = MagicMock(return_value=b"fake pdf")
    sanitize = MagicMock(return_value=clean_payload)
    monkeypatch.setattr("app.service.save.sanitize_payload", sanitize)
    monkeypatch.setitem(RENDERERS, payload_type, renderer)

    assert render_pdf(payload) == b"fake pdf"

    sanitize.assert_called_once_with(payload)
    renderer.assert_called_once_with(clean_payload)


def test_render_pdf_rejects_unsupported_payload_type():
    class UnsupportedPayload:
        pass

    with pytest.raises(PermanentError) as exc_info:
        render_pdf(UnsupportedPayload())

    assert exc_info.value.message == "Renderer type (UnsupportedPayload) not found."
    assert exc_info.value.client_message == "Unsupported document type."


def test_render_pdf_wraps_renderer_failure(monkeypatch):
    renderer = MagicMock(side_effect=ValueError("bad input"))
    monkeypatch.setitem(RENDERERS, NoticePdfPayload, renderer)

    with pytest.raises(PermanentError) as exc_info:
        render_pdf(notice_payload())

    assert exc_info.value.message == "Render failed: bad input"
    assert exc_info.value.__cause__ is renderer.side_effect


def test_process_notice_message_skips_cached_pdf(monkeypatch):
    request = NoticePdfRequest(request_id="notice-cached", payload=notice_payload())
    get_pdf = MagicMock(return_value=b"already cached")
    render = MagicMock()
    publish = MagicMock()
    monkeypatch.setattr("app.service.save.event_publisher.get_notice_pdf", get_pdf)
    monkeypatch.setattr("app.service.save.render_pdf", render)
    monkeypatch.setattr(
        "app.service.save.event_publisher.task_ready_with_file", publish
    )

    assert process_notice_message(request) is True

    get_pdf.assert_called_once_with("notice-cached")
    render.assert_not_called()
    publish.assert_not_called()


def test_process_notice_message_renders_and_publishes_pdf(monkeypatch):
    request = NoticePdfRequest(request_id="notice-new", payload=notice_payload())
    pdf_bytes = b"generated pdf"
    get_pdf = MagicMock(return_value=None)
    render = MagicMock(return_value=pdf_bytes)
    publish = MagicMock()
    monkeypatch.setattr("app.service.save.event_publisher.get_notice_pdf", get_pdf)
    monkeypatch.setattr("app.service.save.render_pdf", render)
    monkeypatch.setattr(
        "app.service.save.event_publisher.task_ready_with_file", publish
    )

    assert process_notice_message(request) is True

    get_pdf.assert_called_once_with("notice-new")
    render.assert_called_once_with(request.payload)
    publish.assert_called_once_with("notice-new", pdf_bytes)
