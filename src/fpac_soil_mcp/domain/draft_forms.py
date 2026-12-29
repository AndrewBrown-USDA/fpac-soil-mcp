"""Populate caller-provided AcroForm PDFs as non-official FPPA review drafts."""

from __future__ import annotations

import base64
import binascii
from io import BytesIO
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.models.lesa import PreliminaryLESAResponse

DRAFT_WATERMARK = "PRELIMINARY SCREENING - NOT AN OFFICIAL NRCS DETERMINATION"
MAX_TEMPLATE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 20
PROTECTED_TERMS = ("sign", "certif", "approv", "determination", "official")


class DraftFormMetadata(BaseModel):
    """Project details supplied by the requesting agency for the draft."""

    model_config = ConfigDict(extra="forbid")

    project_name: str = Field(min_length=1)
    agency: str = Field(min_length=1)
    project_type: str = Field(min_length=1)
    county: str = Field(min_length=1)
    state: str = Field(min_length=1)
    date_received: str | None = None
    date_evaluated: str | None = None


class DraftFormResult(BaseModel):
    """Base64 PDF artifact and a record of what was or was not populated."""

    form_type: Literal["AD-1006", "NRCS-CPA-106"]
    pdf_base64: str
    filled_fields: list[str]
    missing_values: list[str]
    watermark: str = DRAFT_WATERMARK
    regulatory_notice: str = REGULATORY_NOTICE


def _draft_overlay(width: float, height: float) -> bytes:
    stream = BytesIO()
    pdf = canvas.Canvas(stream, pagesize=(width, height))
    pdf.setFillColorRGB(0.65, 0.1, 0.1)
    pdf.setFillAlpha(0.65)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawCentredString(width / 2, height - 23, DRAFT_WATERMARK)
    pdf.drawCentredString(width / 2, 20, DRAFT_WATERMARK)
    pdf.setFillAlpha(0.18)
    pdf.saveState()
    pdf.translate(width / 2, height / 2)
    pdf.rotate(35)
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawCentredString(0, 0, DRAFT_WATERMARK)
    pdf.restoreState()
    pdf.showPage()
    pdf.save()
    return stream.getvalue()


def populate_draft_form(
    form_type: Literal["AD-1006", "NRCS-CPA-106"],
    template_base64: str,
    metadata: DraftFormMetadata,
    field_map: dict[str, str],
    lesa: PreliminaryLESAResponse | None = None,
    additional_values: dict[str, str] | None = None,
) -> DraftFormResult:
    """Fill named text fields in a user-supplied PDF, never official or signature fields.

    field_map maps semantic keys (such as project_name or le_score) to the actual
    field names in the supplied fillable PDF. Unavailable values stay blank.
    """
    if not field_map:
        raise ValueError("field_map must map at least one value to a PDF text field.")
    if lesa is not None:
        expected = "site" if form_type == "AD-1006" else "corridor"
        if lesa.project_type != expected or lesa.project_name != metadata.project_name:
            raise ValueError(
                "LESA project name and type must match the requested form and metadata."
            )

    values = {**metadata.model_dump(), "le_score": None, "sa_score": None, "total_score": None}
    if lesa is not None:
        le = lesa.land_evaluation.candidate_le_score
        values.update(
            {
                "le_score": f"{le:g}" if le is not None else None,
                "sa_score": (
                    f"{lesa.site_assessment.total_points:g}"
                    if lesa.site_assessment.evaluation_status == "complete"
                    else None
                ),
                "total_score": (
                    f"{lesa.total_lesa_score:g}"
                    if lesa.threshold_status == "evaluated"
                    and lesa.site_assessment.evaluation_status == "complete"
                    and lesa.total_lesa_score is not None
                    else None
                ),
            }
        )
    for key, value in (additional_values or {}).items():
        if key in values:
            raise ValueError(f"Additional value cannot override a project or scoring field: {key}")
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Additional value {key!r} must be a non-empty string.")
        if key not in field_map:
            raise ValueError(f"Additional value has no PDF field mapping: {key}")
        values[key] = value

    for key, name in field_map.items():
        if not key.strip() or not isinstance(name, str) or not name.strip():
            raise ValueError("Field map keys and PDF field names must be non-empty strings.")
        if any(term in key.lower() or term in name.lower() for term in PROTECTED_TERMS):
            raise ValueError(
                f"Official, determination, certification and signature fields cannot be filled: {key}"
            )
        if key not in values:
            raise ValueError(f"No supplied value or known field for semantic key: {key}")
    if len(set(field_map.values())) != len(field_map):
        raise ValueError("Each semantic key must map to a distinct PDF field.")

    if len(template_base64) > MAX_TEMPLATE_BYTES * 4 // 3 + 8:
        raise ValueError("PDF template exceeds the 10 MiB limit.")
    try:
        template = base64.b64decode(template_base64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("PDF template must be valid base64.") from exc
    if len(template) > MAX_TEMPLATE_BYTES or not template.startswith(b"%PDF-"):
        raise ValueError("PDF template must be a PDF no larger than 10 MiB.")
    reader = PdfReader(BytesIO(template), strict=True)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDF templates are not supported.")
    if not 1 <= len(reader.pages) <= MAX_PAGES:
        raise ValueError("PDF template must contain between 1 and 20 pages.")
    acroform = reader.trailer["/Root"].get("/AcroForm")
    if acroform is not None and acroform.get_object().get("/XFA"):
        raise ValueError("XFA forms are not supported; provide a fillable AcroForm PDF.")
    fields = reader.get_fields() or {}
    if not fields:
        raise ValueError("PDF template has no fillable AcroForm fields.")
    if any(field.get("/FT") == "/Sig" and field.get("/V") for field in fields.values()):
        raise ValueError("Signed PDF templates cannot be used for preliminary drafts.")
    for name in field_map.values():
        if name not in fields:
            raise ValueError(f"PDF text field not found: {name}")
        if fields[name].get("/FT") != "/Tx":
            raise ValueError(f"Only PDF text fields can be populated: {name}")
        if fields[name].get("/Ff", 0) & 1:
            raise ValueError(f"Read-only PDF field cannot be populated: {name}")

    filled = {
        field_map[key]: value
        for key, value in values.items()
        if key in field_map and value is not None
    }
    if not filled:
        raise ValueError("No mapped fields have available values.")
    writer = PdfWriter()
    writer.append(reader)
    writer.update_page_form_field_values(None, filled, auto_regenerate=False)
    for page in writer.pages:
        overlay = PdfReader(
            BytesIO(_draft_overlay(float(page.mediabox.width), float(page.mediabox.height)))
        )
        page.merge_page(overlay.pages[0])
    output = BytesIO()
    writer.write(output)
    return DraftFormResult(
        form_type=form_type,
        pdf_base64=base64.b64encode(output.getvalue()).decode("ascii"),
        filled_fields=list(filled),
        missing_values=[key for key in field_map if values[key] is None],
    )
