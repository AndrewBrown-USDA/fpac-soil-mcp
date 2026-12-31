"""Review-only AD-1006 and CPA-106 AcroForm output."""

import base64
import hashlib
from io import BytesIO

import pytest
from fastmcp import Client
from mcp.types import EmbeddedResource
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, RectangleObject, TextStringObject
from reportlab.pdfgen import canvas

from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.core.privacy import ProhibitedPersonalDataError
from fpac_soil_mcp.domain.draft_forms import (
    DRAFT_WATERMARK,
    MAX_ARTIFACT_BYTES,
    MAX_TEMPLATE_BYTES,
    populate_draft_form,
)
from fpac_soil_mcp.mcp.app import create_mcp_server
from fpac_soil_mcp.models.draft_forms import (
    DraftFormMapping,
    DraftFormMappingEntry,
    DraftFormMetadata,
    DraftFormTemplate,
)
from fpac_soil_mcp.models.lesa import (
    LandEvaluationSummary,
    PreliminaryLESAResponse,
    SiteAssessmentSummary,
)


@pytest.fixture
def template() -> DraftFormTemplate:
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
    return DraftFormTemplate(
        media_type="application/pdf",
        content_base64=base64.b64encode(stream.getvalue()).decode("ascii"),
    )


@pytest.fixture
def metadata() -> DraftFormMetadata:
    return DraftFormMetadata(
        project_name="Pipeline A",
        agency="Example Agency",
        project_type="Pipeline",
        county="Example",
        state="CO",
    )


def mapping(*entries: tuple[str, str, bool]) -> DraftFormMapping:
    return DraftFormMapping(
        schema_version="1.0",
        template_id="caller-template",
        template_revision="rev-3",
        mappings=[
            DraftFormMappingEntry(
                semantic_key=key,
                pdf_field_name=field,
                required=required,
            )
            for key, field, required in entries
        ],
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
        template=template,
        metadata=metadata,
        mapping=mapping(
            ("project_name", "ProjectName", True),
            ("le_score", "LE", True),
            ("sa_score", "SA", False),
            ("total_score", "Total", False),
            ("county_major_crops", "CountyCrops", False),
        ),
        inputs_confirmed=True,
        lesa=lesa,
        additional_values={"county_major_crops": "Wheat"},
    )
    reader = PdfReader(BytesIO(result.pdf_bytes))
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
    assert result.metadata.populated_semantic_keys == [
        "project_name",
        "le_score",
        "sa_score",
        "total_score",
        "county_major_crops",
    ]
    assert result.metadata.missing_required_semantic_keys == []
    assert result.metadata.missing_optional_semantic_keys == []
    assert result.metadata.inputs_confirmed is True
    assert result.metadata.template_id == "caller-template"
    assert result.metadata.template_revision == "rev-3"
    assert (
        result.metadata.template_sha256
        == hashlib.sha256(base64.b64decode(template.content_base64)).hexdigest()
    )
    assert result.metadata.artifact_sha256 == hashlib.sha256(result.pdf_bytes).hexdigest()
    assert result.metadata.watermark == DRAFT_WATERMARK
    assert result.metadata.regulatory_notice == REGULATORY_NOTICE
    assert all("Wheat" not in repr(item.model_dump()) for item in result.metadata.provenance)
    assert "Pipeline A" not in repr(result.metadata.model_dump())
    assert "Wheat" not in repr(result.metadata.model_dump())
    assert result.metadata.provenance[-1].source_kind == "additional_value"
    assert result.metadata.provenance[-1].source_path == "additional_values.county_major_crops"


def test_incomplete_values_remain_blank_and_report_required_optional_keys(template, metadata):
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
        mapping(
            ("project_name", "ProjectName", True),
            ("le_score", "LE", True),
            ("sa_score", "SA", False),
            ("total_score", "Total", False),
        ),
        True,
        lesa,
    )
    assert result.metadata.populated_semantic_keys == ["project_name"]
    assert result.metadata.missing_required_semantic_keys == ["le_score"]
    assert result.metadata.missing_optional_semantic_keys == ["sa_score", "total_score"]
    fields = PdfReader(BytesIO(result.pdf_bytes)).get_fields()
    assert fields["ProjectName"].get("/V") == "Pipeline A"
    assert all(fields[name].get("/V") in (None, "") for name in ("LE", "SA", "Total"))


def test_rejects_missing_caller_confirmation(template, metadata):
    with pytest.raises(ValueError, match="inputs_confirmed must be true"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            mapping(("project_name", "ProjectName", True)),
            False,
        )


def test_rejects_oversized_input_template(metadata):
    oversized = DraftFormTemplate(
        media_type="application/pdf",
        content_base64="A" * (MAX_TEMPLATE_BYTES * 4 // 3 + 9),
    )
    with pytest.raises(ValueError, match="exceeds the 10 MiB limit"):
        populate_draft_form(
            "AD-1006",
            oversized,
            metadata,
            mapping(("project_name", "ProjectName", True)),
            True,
        )


def test_rejects_oversized_generated_artifact(template, metadata, monkeypatch):
    def write_oversized(_writer, stream):
        stream.write(b"%PDF-" + b"x" * MAX_ARTIFACT_BYTES)

    monkeypatch.setattr("fpac_soil_mcp.domain.draft_forms.PdfWriter.write", write_oversized)
    with pytest.raises(ValueError, match="Generated PDF exceeds the 10 MiB limit"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            mapping(("project_name", "ProjectName", True)),
            True,
        )


def test_rejects_protected_alternate_pdf_field_name(template, metadata):
    reader = PdfReader(BytesIO(base64.b64decode(template.content_base64)))
    for page in reader.pages:
        for annotation_ref in page.get("/Annots", []):
            annotation = annotation_ref.get_object()
            if annotation.get("/T") == "DesignAgency":
                annotation[NameObject("/TU")] = TextStringObject("Signature")
    writer = PdfWriter()
    writer.append(reader)
    output = BytesIO()
    writer.write(output)
    protected_template = DraftFormTemplate(
        media_type="application/pdf",
        content_base64=base64.b64encode(output.getvalue()).decode("ascii"),
    )

    with pytest.raises(ValueError, match="cannot be filled"):
        populate_draft_form(
            "AD-1006",
            protected_template,
            metadata,
            mapping(("agency", "DesignAgency", True)),
            True,
        )


def test_design_field_name_is_not_mistaken_for_signature(template, metadata):
    result = populate_draft_form(
        "AD-1006", template, metadata, mapping(("agency", "DesignAgency", True)), True
    )
    fields = PdfReader(BytesIO(result.pdf_bytes)).get_fields()
    assert fields["DesignAgency"].get("/V") == "Example Agency"


def test_rejects_prohibited_additional_personal_data(template, metadata):
    with pytest.raises(ProhibitedPersonalDataError, match="owner_name"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            mapping(("owner_name", "CountyCrops", True)),
            True,
            additional_values={"owner_name": "Private Person"},
        )


def test_watermark_is_placed_inside_nonzero_cropbox(template, metadata):
    reader = PdfReader(BytesIO(base64.b64decode(template.content_base64)))
    for page in reader.pages:
        page.mediabox = RectangleObject((1000, 1000, 1612, 1792))
        page.cropbox = RectangleObject((1000, 1000, 1612, 1792))
    writer = PdfWriter()
    writer.append(reader)
    output = BytesIO()
    writer.write(output)
    offset_template = DraftFormTemplate(
        media_type="application/pdf",
        content_base64=base64.b64encode(output.getvalue()).decode("ascii"),
    )

    result = populate_draft_form(
        "AD-1006",
        offset_template,
        metadata,
        mapping(("project_name", "ProjectName", True)),
        True,
    )
    output_reader = PdfReader(BytesIO(result.pdf_bytes))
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
    ("entries", "message"),
    [
        ([("project_name", "Missing", True)], "not found"),
        ([("project_name", "Signature", True)], "cannot be filled"),
        ([("unknown", "ProjectName", True)], "No supplied value"),
        (
            [("project_name", "ProjectName", True), ("project_name", "LE", False)],
            "exactly one",
        ),
        (
            [("project_name", "ProjectName", True), ("agency", "ProjectName", False)],
            "distinct",
        ),
    ],
)
def test_rejects_bad_field_mappings(template, metadata, entries, message):
    with pytest.raises(ValueError, match=message):
        populate_draft_form("AD-1006", template, metadata, mapping(*entries), True)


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
            "NRCS-CPA-106",
            template,
            metadata,
            mapping(("project_name", "ProjectName", True)),
            True,
            lesa,
        )
    with pytest.raises(ValueError, match="must be a PDF"):
        populate_draft_form(
            "AD-1006",
            DraftFormTemplate(
                media_type="application/pdf",
                content_base64=base64.b64encode(b"not PDF").decode(),
            ),
            metadata,
            mapping(("project_name", "ProjectName", True)),
            True,
        )


def test_additional_values_require_mapping(template, metadata):
    with pytest.raises(ValueError, match="no PDF field mapping"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            mapping(("project_name", "ProjectName", True)),
            True,
            additional_values={"county_major_crops": "Wheat"},
        )


@pytest.mark.parametrize(
    ("semantic_key", "pdf_field_name"),
    [("project_name", "ProjectName"), ("le_score", "LE")],
)
def test_additional_values_cannot_override_metadata_or_lesa(
    template, metadata, semantic_key, pdf_field_name
):
    lesa = PreliminaryLESAResponse(
        project_name=metadata.project_name,
        project_type="site",
        land_evaluation=LandEvaluationSummary(candidate_le_score=62),
        site_assessment=SiteAssessmentSummary(total_points=80, evaluation_status="complete"),
        total_lesa_score=142,
        regulatory_notice=REGULATORY_NOTICE,
    )

    with pytest.raises(ValueError, match="cannot override a project or scoring field"):
        populate_draft_form(
            "AD-1006",
            template,
            metadata,
            mapping((semantic_key, pdf_field_name, True)),
            True,
            lesa=lesa,
            additional_values={semantic_key: "caller-substituted-value"},
        )


@pytest.mark.asyncio
async def test_mcp_tool_returns_embedded_pdf_and_metadata_only(template, metadata):
    async with Client(create_mcp_server()) as client:
        response = await client.call_tool(
            "populate_draft_form",
            {
                "form_type": "AD-1006",
                "template": template.model_dump(),
                "metadata": metadata.model_dump(),
                "mapping": mapping(("project_name", "ProjectName", True)).model_dump(),
                "inputs_confirmed": True,
            },
        )
        tool = next(
            item for item in await client.list_tools() if item.name == "populate_draft_form"
        )
    assert not response.is_error
    data = response.structured_content
    assert "pdf_base64" not in data
    assert data["template_id"] == "caller-template"
    assert tool.output_schema["type"] == "object"
    assert "artifact_sha256" in tool.output_schema["properties"]
    assert "pdf_base64" not in tool.output_schema["properties"]
    embedded = next(block for block in response.content if isinstance(block, EmbeddedResource))
    assert embedded.resource.mime_type == "application/pdf"
    pdf_bytes = base64.b64decode(embedded.resource.blob)
    reader = PdfReader(BytesIO(pdf_bytes))
    assert reader.get_fields()["ProjectName"].get("/V") == "Pipeline A"
    assert data["watermark"] == DRAFT_WATERMARK
