import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from celery.exceptions import SoftTimeLimitExceeded

from app.broker.tasks import generate_pdf_task
from app.publishers.event_consumer import EventConsumer
from app.utils.exceptions import PermanentError


def test_generate_pdf_task_publishes_to_redis_on_success(monkeypatch):
    request_data = {
        "request_id": "task-1",
        "user_id": 1,
        "payload": {"route": {"from_place": "A", "to_place": "B"}},
    }
    monkeypatch.setattr(
        "app.broker.tasks.handle_generate_pdf",
        MagicMock(return_value={"status": "completed"}),
    )
    mock_task_processing = MagicMock()
    monkeypatch.setattr(
        "app.broker.tasks.event_publisher.task_processing", mock_task_processing
    )
    mock_task_ready = MagicMock()
    monkeypatch.setattr("app.broker.tasks.event_publisher.task_ready", mock_task_ready)
    generate_pdf_task(request_data)
    mock_task_ready.assert_called_once()


def test_generate_pdf_task_publishes_failed_on_error(monkeypatch):
    request_data = {
        "request_id": f"task-{uuid.uuid4().hex[:8]}",
        "user_id": 1,
        "payload": {"route": {"from_place": "A", "to_place": "B"}},
    }
    monkeypatch.setattr(
        "app.broker.tasks.handle_generate_pdf",
        MagicMock(side_effect=PermanentError("Render error", "Bad data")),
    )
    mock_task_processing = MagicMock()
    monkeypatch.setattr(
        "app.broker.tasks.event_publisher.task_processing", mock_task_processing
    )
    mock_task_failed = MagicMock()
    monkeypatch.setattr(
        "app.broker.tasks.event_publisher.task_failed", mock_task_failed
    )
    result = generate_pdf_task.apply(args=[request_data])
    assert result.failed() is True
    mock_task_failed.assert_called_once_with(request_data["request_id"], "Bad data")


@pytest.mark.asyncio
async def test_event_consumer_reads_from_cache():
    mock_redis = AsyncMock()
    expected_data = {"status": "ready", "url": "http://test/download"}
    mock_redis.get.side_effect = [None, None, json.dumps(expected_data)]
    consumer = EventConsumer(client=mock_redis)
    results = []
    async for item in consumer.wait_for_result(
        "test-id", max_attempts=5, time_sleep=0.01
    ):
        results.append(item)
    assert len(results) == 1
    assert results[0] == expected_data
    assert mock_redis.get.call_count == 3


@pytest.mark.asyncio
async def test_event_consumer_returns_none_on_timeout():
    mock_redis = AsyncMock()
    mock_redis.get.return_value = None
    consumer = EventConsumer(client=mock_redis)
    results = []
    async for item in consumer.wait_for_result(
        "test-id", max_attempts=3, time_sleep=0.01
    ):
        results.append(item)
    assert len(results) == 1
    assert results[0]["status"] == "failed"
    assert results[0]["reason"] == "timeout"


def test_task_propagates_permanent_error(monkeypatch):
    # 1. Мокаем бизнес-логику, чтобы она кидала ошибку
    monkeypatch.setattr(
        "app.broker.tasks.handle_generate_pdf",
        MagicMock(
            side_effect=PermanentError("Bad data", client_message="Ошибка данных")
        ),
    )

    # 2. Мокаем EventPublisher, чтобы не лезть в реальный Redis
    mock_task_failed = MagicMock()
    monkeypatch.setattr(
        "app.broker.tasks.event_publisher.task_failed", mock_task_failed
    )
    monkeypatch.setattr("app.broker.tasks.event_publisher.task_processing", MagicMock())

    # 3. Запускаем таску (используем .apply, чтобы поймать статус FAILURE)
    result = generate_pdf_task.apply(
        args=[
            {
                "request_id": "test-err-1",
                "user_id": 1,
                "payload": {"route": {"from_place": "A", "to_place": "B"}},
            }
        ]
    )

    # 4. Проверяем, что ошибка НЕ проглочена
    assert result.failed() is True
    assert isinstance(result.result, PermanentError)

    # 5. Проверяем, что клиенту ушел статус failed
    mock_task_failed.assert_called_once_with("test-err-1", "Ошибка данных")


def test_generate_pdf_task_has_time_limits():
    # Проверяем, что в декораторе заданы лимиты
    assert generate_pdf_task.time_limit == 30
    assert generate_pdf_task.soft_time_limit == 25


def test_generate_pdf_task_handles_soft_timeout(monkeypatch):
    request_data = {
        "request_id": "timeout-test-1",
        "user_id": 1,
        "payload": {"route": {"from_place": "A", "to_place": "B"}},
    }

    # 1. Мокаем бизнес-логику, чтобы она кинула таймаут
    monkeypatch.setattr(
        "app.broker.tasks.handle_generate_pdf",
        MagicMock(side_effect=SoftTimeLimitExceeded()),
    )

    # 2. Мокаем публикацию в Redis (чтобы проверить, что клиенту ушел failed)
    mock_task_failed = MagicMock()
    monkeypatch.setattr(
        "app.broker.tasks.event_publisher.task_failed", mock_task_failed
    )
    monkeypatch.setattr("app.broker.tasks.event_publisher.task_processing", MagicMock())

    # 3. Запускаем таску
    result = generate_pdf_task.apply(args=[request_data])

    # 4. Проверяем, что таска упала
    assert result.failed() is True
    assert isinstance(result.result, SoftTimeLimitExceeded)

    # 5. Проверяем, что клиенту ушло понятное сообщение
    mock_task_failed.assert_called_once_with(
        "timeout-test-1", "Превышено время генерации. Попробуйте позже."
    )


@pytest.mark.asyncio
async def test_event_consumer_timeout_but_still_processing():
    mock_redis = AsyncMock()
    # Всегда возвращаем статус processing
    mock_redis.get.return_value = json.dumps(
        {"status": "processing", "message": "Rendering..."}
    )

    consumer = EventConsumer(client=mock_redis)

    results = []
    # max_attempts=3, time_sleep=0.01 (быстро для теста)
    async for item in consumer.wait_for_result(
        "test-id", max_attempts=3, time_sleep=0.01
    ):
        results.append(item)

    # Должны получить два processing (первый и последний) и один timeout
    assert len(results) == 2
    assert results[0]["status"] == "processing"
    assert results[-1]["status"] == "timeout"
    assert results[-1]["last_known_status"] == "processing"  # Проверяем флаг!


@pytest.mark.asyncio
async def test_event_consumer_timeout_and_failed():
    mock_redis = AsyncMock()
    # Всегда пусто (воркер даже не начал)
    mock_redis.get.return_value = None

    consumer = EventConsumer(client=mock_redis)

    results = []
    async for item in consumer.wait_for_result(
        "test-id", max_attempts=3, time_sleep=0.01
    ):
        results.append(item)

    # Должны получить только timeout с failed
    assert len(results) == 1
    assert results[0]["status"] == "failed"
    assert (
        results[0]["reason"]
        == "Задача не была запущена или завершилась с ошибкой без уведомления."
    )
