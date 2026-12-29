"""Review-only AD-1006 and CPA-106 AcroForm output."""

import base64
from io import BytesIO

import pytest
from fastmcp import Client
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, RectangleObject, TextStringObject
from reportlab.pdfgen import canvas

from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.core.privacy import ProhibitedPersonalDataError
from fpac_soil_mcp.domain.draft_forms import (
    DRAFT_WATERMARK,
    DraftFormMetadata,
    populate_draft_form,
)
from fpac_soil_mcp.mcp.app import create_mcp_server
from fpac_soil_mcp.models.lesa import (
    LandEvaluationSummary,
    PreliminaryLESAResponse,
    SiteAssessmentSummary,
)


@pytest.fixture
def template() -> str:
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    names = ("ProjectName", "LE", "SA", "Total", "CountyCrops", "Signature", "DesignAgency")
    for name in names:
        pdf.acroForm.textfield(
            name=name,
            value="99" if name == "LE" else "",
            x=50,
            y=700 - 30 * len(pdf.acroForm.fields),
            width=240,
        )
    pdf.showPage()
    pdf.showPage()
    pdf.save()
    return base64.b64encode(stream.getvalue()).decode("ascii")


@pytest.fixture
def metadata() -> DraftFormMetadata:
    return DraftFormMetadata(
        project_name="Pipeline A",
        agency="Example Agency",
        project_type="Pipeline",
        county="Example",
        state="CO",
    )


@pytest.mark.parametrize(
    ("form_type", "project_type"),
    [("AD-1006", "site"), ("NRCS-CPA-106", "corridor")],
)
def test_populates_and_watermarks_both_form_types(template, metadata, form_type, project_type):
    lesa = PreliminaryLESAResponse(
        project_name="Pipeline A",
        project_type=project_type,
        land_evaluation=LandEvaluationSummary(candidate_le_score=62),
        site_assessment=SiteAssessmentSummary(total_points=80, evaluation_status="complete"),
        total_lesa_score=142,
        regulatory_notice=REGULATORY_NOTICE,
    )
    result = populate_draft_form(
        form_type=form_type,
        template_base64=template,
        metadata=metadata,
        field_map={
            "project_name": "ProjectName",
            "le_score": "LE",
            "sa_score": "SA",
            "total_score": "Total",
            "county_major_crops": "CountyCrops",
        },
        lesa=lesa,
        additional_values={"county_major_crops": "Wheat"},
    )
    reader = PdfReader(BytesIO(base64.b64decode(result.pdf_base64)))
    assert len(reader.pages) == 2
    fields = reader.get_fields()
    assert {
        name: fields[name].get("/V") for name in ("ProjectName", "LE", "SA", "Total", "CountyCrops")
    } == {
        "ProjectName": "Pipeline A",
        "LE": "62",
        "SA": "80",
        "Total": "142",
        "CountyCrops": "Wheat",
    }
    assert fields["Signature"].get("/V") in (None, "")
    assert all(DRAFT_WATERMARK in page.extract_text() for page in reader.pages)
    assert result.missing_values == []
    assert result.regulatory_notice == REGULATORY_NOTICE


def test_incomplete_scores_are_not_presented_as_evaluated(template, metadata):
    lesa = PreliminaryLESAResponse(
        project_name="Pipeline A",
        project_type="corridor",
        land_evaluation=LandEvaluationSummary(candidate_le_score=None),
        site_assessment=SiteAssessmentSummary(total_points=90, evaluation_status="incomplete"),
        total_lesa_score=None,
        threshold_status="not_evaluated",
        mandatory_alternatives_required=None,
        regulatory_notice=REGULATORY_NOTICE,
    )
    result = populate_draft_form(
        "NRCS-CPA-106",
        template,
        metadata,
        {"project_name": "ProjectName", "le_score": "LE", "sa_score": "SA", "total_score": "Total"},
        lesa,
    )
    assert result.missing_values == ["le_score", "sa_score", "total_score"]
    fields = PdfReader(BytesIO(base64.b64decode(result.pdf_base64))).get_fields()
    assert fields["ProjectName"].get("/V") == "Pipeline A"
    assert all(fields[name].get("/V") in (None, "") for name in ("LE", "SA", "Total"))


def test_rejects_protected_alternate_pdf_field_name(template, metadata):
    reader = PdfReader(BytesIO(base64.b64decode(template)))
    for page in reader.pages:
        for annotation_ref in page.get("/Annots", []):
            annotation = annotation_ref.get_object()
            if annotation.get("/T") == "DesignAgency":
                annotation[NameObject("/TU")] = TextStringObject("Signature")
    writer = PdfWriter()
    writer.append(reader)
    output = BytesIO()
    writer.write(output)
    protected_template = base64.b64encode(output.getvalue()).decode("ascii")

    with pytest.raises(ValueError, match="cannot be filled"):
        populate_draft_form("AD-1006", protected_template, metadata, {"agency": "DesignAgency"})


def test_design_field_name_is_not_mistaken_for_signature(template, metadata):
    result = populate_draft_form("AD-1006", template, metadata, {"agency": "DesignAgency"})
    fields = PdfReader(BytesIO(base64.b64decode(result.pdf_base64))).get_fields()
    assert fields["DesignAgency"].get("/V") == "Example Agency"


def test_rejects_prohibited_additional_personal_data(template, metadata):
    with pytest.raises(ProhibitedPersonalDataError, match="owner_name"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            {"owner_name": "CountyCrops"},
            additional_values={"owner_name": "Private Person"},
        )


def test_watermark_is_placed_inside_nonzero_cropbox(template, metadata):
    reader = PdfReader(BytesIO(base64.b64decode(template)))
    for page in reader.pages:
        page.mediabox = RectangleObject((1000, 1000, 1612, 1792))
        page.cropbox = RectangleObject((1000, 1000, 1612, 1792))
    writer = PdfWriter()
    writer.append(reader)
    output = BytesIO()
    writer.write(output)
    offset_template = base64.b64encode(output.getvalue()).decode("ascii")

    result = populate_draft_form(
        "AD-1006", offset_template, metadata, {"project_name": "ProjectName"}
    )
    output_reader = PdfReader(BytesIO(base64.b64decode(result.pdf_base64)))
    visible_watermarks = []
    for page in output_reader.pages:
        page.extract_text(
            visitor_text=lambda text, matrix, _text_matrix, _font, _size: (
                visible_watermarks.append((text, matrix[4], matrix[5]))
                if DRAFT_WATERMARK in text
                else None
            )
        )
    assert visible_watermarks
    assert any(1000 <= x <= 1612 and 1000 <= y <= 1792 for _, x, y in visible_watermarks)


@pytest.mark.parametrize(
    ("field_map", "message"),
    [
        ({"project_name": "Missing"}, "not found"),
        ({"project_name": "Signature"}, "cannot be filled"),
        ({"unknown": "ProjectName"}, "No supplied value"),
        ({"project_name": "ProjectName", "agency": "ProjectName"}, "distinct"),
    ],
)
def test_rejects_bad_field_mappings(template, metadata, field_map, message):
    with pytest.raises(ValueError, match=message):
        populate_draft_form("AD-1006", template, metadata, field_map)


def test_rejects_mismatched_scoring_and_non_pdf(template, metadata):
    lesa = PreliminaryLESAResponse(
        project_name="Pipeline A",
        project_type="site",
        land_evaluation=LandEvaluationSummary(),
        site_assessment=SiteAssessmentSummary(),
        regulatory_notice=REGULATORY_NOTICE,
    )
    with pytest.raises(ValueError, match="must match"):
        populate_draft_form(
            "NRCS-CPA-106", template, metadata, {"project_name": "ProjectName"}, lesa
        )
    with pytest.raises(ValueError, match="must be a PDF"):
        populate_draft_form(
            "AD-1006",
            base64.b64encode(b"not PDF").decode(),
            metadata,
            {"project_name": "ProjectName"},
        )


def test_missing_lesa_is_reported_and_unused_values_are_rejected(template, metadata):
    result = populate_draft_form(
        "AD-1006", template, metadata, {"project_name": "ProjectName", "le_score": "LE"}
    )
    assert result.missing_values == ["le_score"]
    fields = PdfReader(BytesIO(base64.b64decode(result.pdf_base64))).get_fields()
    assert fields["LE"].get("/V") in (None, "")
    with pytest.raises(ValueError, match="no PDF field mapping"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            {"project_name": "ProjectName"},
            additional_values={"county_major_crops": "Wheat"},
        )


@pytest.mark.asyncio
async def test_mcp_tool_returns_populated_pdf(template, metadata):
    async with Client(create_mcp_server()) as client:
        response = await client.call_tool(
            "populate_draft_form",
            {
                "form_type": "AD-1006",
                "template_base64": template,
                "metadata": metadata.model_dump(),
                "field_map": {"project_name": "ProjectName"},
            },
        )
    assert not response.is_error
    data = response.structured_content
    reader = PdfReader(BytesIO(base64.b64decode(data["pdf_base64"])))
    assert reader.get_fields()["ProjectName"].get("/V") == "Pipeline A"
    assert data["watermark"] == DRAFT_WATERMARK
