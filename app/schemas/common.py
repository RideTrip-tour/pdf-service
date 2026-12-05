from pydantic import BaseModel

from app.schemas.notice import NoticePdfPayload
from app.schemas.tour import TourPdfPayload


class TourPdfRequest(BaseModel):
    request_id: str
    user_id: int | None = None
    payload: TourPdfPayload


class NoticePdfRequest(BaseModel):
    request_id: str
    payload: NoticePdfPayload
