from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from app.schemas.notice import NoticePdfPayload
from app.schemas.tour import TourPdfPayload

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml", "xhtml"]),
)


def _render(template_name: str, **context) -> bytes:
    template = env.get_template(template_name)
    html = template.render(**context)
    return HTML(string=html).write_pdf()


def render_tour_pdf(payload: TourPdfPayload) -> bytes:
    return _render("tour_template.html", payload=payload)


def render_notice_pdf(payload: NoticePdfPayload) -> bytes:
    return _render("notice_template.html", payload=payload)


def render_pdf(payload: TourPdfPayload | NoticePdfPayload) -> bytes:
    if isinstance(payload, NoticePdfPayload):
        return render_notice_pdf(payload)
    return render_tour_pdf(payload)
