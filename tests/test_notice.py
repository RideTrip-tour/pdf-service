import asyncio
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.broker.handlers import handle_generate_pdf
from app.publishers.connectors import PublishResult, RedisEventConnector
from app.publishers.event_publisher import EventPublisher
from app.publishers.task_publisher import TaskPublisher
from app.routes.pdf import router
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.schemas.notice import NoticePdfPayload
from app.service.renderer import render_notice_pdf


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


def test_notice_request_schema_uses_notice_payload():
    request = NoticePdfRequest(request_id="notice-1", payload=notice_payload())
    assert request.payload.documents_money.passport is True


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
