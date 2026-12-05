from justhtml import JustHTML

from app.schemas.notice import NoticePdfPayload
from app.schemas.tour import TourPdfPayload


def sanitize_string(text: str | None) -> str | None:
    if not text:
        return text

    doc = JustHTML(text, fragment=True)
    return doc.to_html(pretty=False)


def sanitize_payload(
    payload: TourPdfPayload | NoticePdfPayload,
) -> TourPdfPayload | NoticePdfPayload:
    if isinstance(payload, NoticePdfPayload):
        return payload

    if payload.route:
        payload.route.from_place = sanitize_string(payload.route.from_place)
        payload.route.to_place = sanitize_string(payload.route.to_place)

    if payload.activity:
        payload.activity = [sanitize_string(activity) for activity in payload.activity]

    if payload.accommodation:
        payload.accommodation.name = sanitize_string(payload.accommodation.name)

    if payload.travelers:
        payload.travelers.group_ski_level = sanitize_string(
            payload.travelers.group_ski_level
        )

    return payload
