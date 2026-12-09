from task_publisher import BaseTaskPublisher, PublishResult

from app.schemas.common import NoticePdfRequest, TourPdfRequest
from app.utils.constants import TASK_NAME


class PdfTaskPublisher(BaseTaskPublisher):
    async def publish(self, request: dict, request_id: str) -> PublishResult:
        return await self._publish(
            queue="pdf",
            task_name=TASK_NAME,
            kwargs={"request_data": request},
            request_id=request_id,
        )

    async def generate_tour_pdf(
        self, request: TourPdfRequest, request_id: str
    ) -> PublishResult:
        request_data = request.model_dump(mode="json")
        request_data["document_type"] = "tour"
        return await self.publish(request_data, request_id)

    async def generate_notice_pdf(
        self, request: NoticePdfRequest, request_id: str
    ) -> PublishResult:
        request_data = request.model_dump(mode="json")
        request_data["document_type"] = "notice"
        return await self.publish(request_data, request_id)
