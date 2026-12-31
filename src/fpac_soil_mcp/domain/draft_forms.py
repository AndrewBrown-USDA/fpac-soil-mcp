"""Populate caller-provided AcroForm PDFs as non-official FPPA review drafts."""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.core.privacy import assert_public_payload
from fpac_soil_mcp.models.draft_forms import (
    DraftFormMapping,
    DraftFormMetadata,
    DraftFormProvenance,
    DraftFormResultMetadata,
    DraftFormTemplate,
    FormType,
)
from fpac_soil_mcp.models.lesa import PreliminaryLESAResponse

DRAFT_WATERMARK = "PRELIMINARY SCREENING - NOT AN OFFICIAL NRCS DETERMINATION"
MAX_TEMPLATE_BYTES = 10 * 1024 * 1024
MAX_ARTIFACT_BYTES = 10 * 1024 * 1024
MAX_PAGES = 20
PROTECTED_SIGN_TOKENS = {"sign", "signed", "signer", "signature", "signing", "signatory"}


def _has_protected_term(value: str) -> bool:
    words = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|\d+", value)
    return any(
        word.lower() in PROTECTED_SIGN_TOKENS
        or word.lower().startswith(("certif", "approv", "determination", "official"))
        for word in words
    )


@dataclass(frozen=True)
class DraftFormResult:
    """Generated PDF bytes and metadata for the MCP artifact boundary."""

    pdf_bytes: bytes
    metadata: DraftFormResultMetadata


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
    form_type: FormType,
    template: DraftFormTemplate,
    metadata: DraftFormMetadata,
    mapping: DraftFormMapping,
    inputs_confirmed: bool,
    lesa: PreliminaryLESAResponse | None = None,
    additional_values: dict[str, str] | None = None,
) -> DraftFormResult:
    """Fill named text fields in a user-supplied PDF, never official or signature fields.

    The versioned mapping identifies caller-selected fields. Unavailable values
    stay blank, and ``inputs_confirmed`` records caller attestation only.
    """
    if inputs_confirmed is not True:
        raise ValueError("inputs_confirmed must be true caller attestation.")
    if lesa is not None:
        expected = "site" if form_type == "AD-1006" else "corridor"
        if lesa.project_type != expected or lesa.project_name != metadata.project_name:
            raise ValueError(
                "LESA project name and type must match the requested form and metadata."
            )

    assert_public_payload(additional_values or {})
    values = {**metadata.model_dump(), "le_score": None, "sa_score": None, "total_score": None}
    mapping_by_key = {entry.semantic_key: entry for entry in mapping.mappings}
    if len(mapping_by_key) != len(mapping.mappings):
        raise ValueError("Each semantic key must have exactly one PDF field mapping.")
    field_map = {entry.semantic_key: entry.pdf_field_name for entry in mapping.mappings}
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
            raise ValueError("Mapping semantic keys and PDF field names must be non-empty strings.")
        if _has_protected_term(key) or _has_protected_term(name):
            raise ValueError(
                f"Official, determination, certification and signature fields cannot be filled: {key}"
            )
        if key not in values:
            raise ValueError(f"No supplied value or known field for semantic key: {key}")
    if len(set(field_map.values())) != len(field_map):
        raise ValueError("Each semantic key must map to a distinct PDF field.")

    template_base64 = template.content_base64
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
        field = fields[name]
        widget = getattr(field, "indirect_reference", None)
        if hasattr(widget, "get_object"):
            widget = widget.get_object()
        alternate_names = (
            field.get("/TU", ""),
            field.get("/TM", ""),
            widget.get("/TU", "") if widget is not None else "",
            widget.get("/TM", "") if widget is not None else "",
        )
        if any(_has_protected_term(str(alternate_name)) for alternate_name in alternate_names):
            raise ValueError(
                f"Official, determination, certification and signature fields cannot be filled: {name}"
            )
        if fields[name].get("/FT") != "/Tx":
            raise ValueError(f"Only PDF text fields can be populated: {name}")
        if fields[name].get("/Ff", 0) & 1:
            raise ValueError(f"Read-only PDF field cannot be populated: {name}")

    field_values = {
        field_map[key]: values[key] if values[key] is not None else "" for key in field_map
    }
    populated = [key for key in field_map if values[key] is not None and values[key] != ""]
    missing_required = [
        key
        for key in field_map
        if mapping_by_key[key].required and (values[key] is None or values[key] == "")
    ]
    missing_optional = [
        key
        for key in field_map
        if not mapping_by_key[key].required and (values[key] is None or values[key] == "")
    ]
    writer = PdfWriter()
    writer.append(reader)
    writer.update_page_form_field_values(None, field_values, auto_regenerate=False)
    for page in writer.pages:
        crop_box = page.cropbox
        left, bottom = float(crop_box.left), float(crop_box.bottom)
        width, height = float(crop_box.width), float(crop_box.height)
        overlay = PdfReader(BytesIO(_draft_overlay(width, height)))
        page.merge_translated_page(overlay.pages[0], left, bottom)
    output = BytesIO()
    writer.write(output)
    artifact = output.getvalue()
    if len(artifact) > MAX_ARTIFACT_BYTES:
        raise ValueError("Generated PDF exceeds the 10 MiB limit.")
    provenance = []
    for key in field_map:
        if key in DraftFormMetadata.model_fields:
            source_kind = "project_metadata"
            source_path = f"metadata.{key}"
        elif key in {"le_score", "sa_score", "total_score"}:
            source_kind = "preliminary_lesa"
            source_path = f"lesa.{key}"
        else:
            source_kind = "additional_value"
            source_path = f"additional_values.{key}"
        provenance.append(
            DraftFormProvenance(
                semantic_key=key,
                source_kind=source_kind,
                source_path=source_path,
                caller_attested=True,
            )
        )
    result_metadata = DraftFormResultMetadata(
        form_type=form_type,
        filename=f"{form_type.lower().replace('-', '_')}_review_draft.pdf",
        template_id=mapping.template_id,
        template_revision=mapping.template_revision,
        template_sha256=hashlib.sha256(template).hexdigest(),
        artifact_sha256=hashlib.sha256(artifact).hexdigest(),
        populated_semantic_keys=populated,
        missing_required_semantic_keys=missing_required,
        missing_optional_semantic_keys=missing_optional,
        inputs_confirmed=inputs_confirmed,
        provenance=provenance,
        watermark=DRAFT_WATERMARK,
        regulatory_notice=REGULATORY_NOTICE,
    )
    return DraftFormResult(pdf_bytes=artifact, metadata=result_metadata)
