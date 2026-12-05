from typing import Any

from app.publishers.connectors import BaseConnector, PublishResult
from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.utils.constants import TASK_NAME


class TaskPublisher:
    def __init__(self, connector: BaseConnector):
        self._connector = connector

    async def _publish(self, request: dict) -> PublishResult:
        return await self._connector.publish(
            queue="pdf", task_name=TASK_NAME, kwargs={"request_data": request}
        )

    async def generate_tour_pdf(self, request: TourPdfRequest) -> PublishResult:
        request_data = request.model_dump(mode="json")
        request_data["document_type"] = "tour"
        return await self._publish(request_data)

    async def generate_notice_pdf(self, request: NoticePdfRequest) -> PublishResult:
        request_data = request.model_dump(mode="json")
        request_data["document_type"] = "notice"
        return await self._publish(request_data)
