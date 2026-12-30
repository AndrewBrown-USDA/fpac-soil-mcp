"""FastMCP tool registrations for FPAC Soil MCP."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING

from fastmcp.tools import ToolResult
from mcp.types import BlobResourceContents, EmbeddedResource

from fpac_soil_mcp.domain.draft_forms import populate_draft_form as build_draft_form
from fpac_soil_mcp.mcp.tools.cdl_tools import (
    _parse_cdl_geometry,
    analyze_cdl_context,
    analyze_cdl_histogram,
)
from fpac_soil_mcp.mcp.tools.exemption_tools import check_urban_area_exemption
from fpac_soil_mcp.mcp.tools.farmers_market_tools import search_farmers_markets
from fpac_soil_mcp.mcp.tools.fppa_tools import (
    explain_fppa_screening_scope,
    list_farmland_classes,
    register_fppa_tools,
)
from fpac_soil_mcp.mcp.tools.lesa_tools import calculate_preliminary_lesa
from fpac_soil_mcp.mcp.tools.results import meta_tool, validated_geometry_tool
from fpac_soil_mcp.mcp.tools.soil_lookup_tools import (
    get_farmland_classification_by_mukey,
    get_farmland_classification_by_point,
    get_soil_interpretations,
    get_soil_polygons_by_geometry,
)
from fpac_soil_mcp.mcp.tools.spatial_analysis_tools import (
    analyze_corridor_fppa,
    analyze_farmland_by_polygon,
)
from fpac_soil_mcp.models.draft_forms import (
    DraftFormMapping,
    DraftFormMetadata,
    DraftFormResultMetadata,
    DraftFormTemplate,
    FormType,
)
from fpac_soil_mcp.models.lesa import PreliminaryLESAResponse
from fpac_soil_mcp.models.spatial import (
    CorridorToolResponse,
    PolygonFarmlandAnalysisResponse,
    SoilPolygonsResponse,
)

if TYPE_CHECKING:
    from fastmcp import FastMCP


def populate_draft_form_tool(
    form_type: FormType,
    template: DraftFormTemplate,
    metadata: DraftFormMetadata,
    mapping: DraftFormMapping,
    inputs_confirmed: bool,
    lesa: PreliminaryLESAResponse | None = None,
    additional_values: dict[str, str] | None = None,
) -> ToolResult:
    """Return a generated PDF as an embedded resource and metadata separately."""
    result = build_draft_form(
        form_type=form_type,
        template=template,
        metadata=metadata,
        mapping=mapping,
        inputs_confirmed=inputs_confirmed,
        lesa=lesa,
        additional_values=additional_values,
    )
    resource = EmbeddedResource(
        type="resource",
        resource=BlobResourceContents(
            uri=f"urn:fpac-soil-mcp:draft-artifact:{result.metadata.artifact_sha256}",
            mimeType="application/pdf",
            blob=base64.b64encode(result.pdf_bytes).decode("ascii"),
        ),
    )
    return ToolResult(
        content=[resource],
        structured_content=result.metadata.model_dump(mode="json"),
    )


populate_draft_form = populate_draft_form_tool


__all__ = [
    "analyze_cdl_context",
    "analyze_cdl_histogram",
    "analyze_corridor_fppa",
    "analyze_farmland_by_polygon",
    "calculate_preliminary_lesa",
    "check_urban_area_exemption",
    "explain_fppa_screening_scope",
    "get_farmland_classification_by_mukey",
    "get_farmland_classification_by_point",
    "get_soil_interpretations",
    "get_soil_polygons_by_geometry",
    "list_farmland_classes",
    "populate_draft_form",
    "register_fppa_tools",
    "register_tools",
    "search_farmers_markets",
]


def register_tools(mcp: FastMCP) -> None:
    """Register all soil and FPPA tools with the provided FastMCP server.

    Args:
        mcp: FastMCP server instance.
    """
    mcp.tool(
        name="populate_draft_form",
        description=(
            "Populate a caller-provided application/pdf AcroForm template using a typed template "
            "and versioned mapping record as a watermarked, review-only AD-1006 or NRCS-CPA-106 "
            "draft (up to 10 MiB and 20 pages). Requires caller attestation inputs_confirmed=true. "
            "Unavailable values remain blank and are reported. Returns an embedded PDF resource "
            "with artifact metadata only in structured output; never fills signatures or issues "
            "an official NRCS determination."
        ),
        output_schema=DraftFormResultMetadata.model_json_schema(),
    )(populate_draft_form_tool)
    mcp.tool(
        name="get_farmland_classification_by_point",
        description=(
            "Query USDA NRCS Soil Data Access (SDA) by WGS84 point coordinates (latitude, longitude) "
            "to retrieve SSURGO soil map unit information, official farmland classification (7 CFR 657), "
            "and FPPA regulatory notice."
        ),
    )(get_farmland_classification_by_point)
    mcp.tool(
        name="get_farmland_classification_by_mukey",
        description=(
            "Query USDA NRCS Soil Data Access (SDA) by Map Unit Key (mukey) to retrieve SSURGO "
            "soil map unit details, official farmland classification (7 CFR 657), and FPPA regulatory notice."
        ),
    )(get_farmland_classification_by_mukey)
    mcp.tool(
        name="analyze_farmland_by_polygon",
        description=(
            "Execute comprehensive FPPA preliminary screening on a GeoJSON Polygon or MultiPolygon AOI. "
            "Calculates total equal-area acreage, checks Census 2020 Urban Area statutory exemption status, "
            "queries intersecting SSURGO map units via SDA with exact spatial clipping, retrieves ratings "
            "for the selected productivity_index (nccpi, csr2, cpi, or storie) to calculate candidate "
            "Land Evaluation (LE) scores, always includes NCCPI v3 per map unit as national baseline "
            "context, and generates acreage breakdowns by farmland classification."
        ),
        output_schema=PolygonFarmlandAnalysisResponse.model_json_schema(),
    )(meta_tool(validated_geometry_tool(analyze_farmland_by_polygon)))
    mcp.tool(
        name="calculate_preliminary_lesa",
        description=(
            "Calculate preliminary Land Evaluation and Site Assessment (LESA) scores and statutory threshold states. "
            "Accepts validated fact-based Site Assessment inputs or rationale-required analyst-proposed overrides, "
            "preserves unavailable and indeterminate criteria, and reports authority/provenance. Performs spatial "
            "SSURGO soil clipping across the AOI geometry, computes area-weighted Land Evaluation (LE, 0-100), "
            "evaluates Site Assessment (SA, 0-160) criteria for Form AD-1006 (site) or Form NRCS-CPA-106 (corridor), "
            "and applies the preliminary 160-point consideration guidance under 7 CFR § 658.4(c)(2)-(4) "
            "without issuing an official determination."
        ),
    )(calculate_preliminary_lesa)
    mcp.tool(
        name="get_soil_polygons_by_geometry",
        description=(
            "Retrieve intersecting SSURGO soil map unit polygon geometries and attributes as a GeoJSON "
            "FeatureCollection for a Polygon or MultiPolygon AOI, with support for server-side clipping and geodesic acreage."
        ),
        output_schema=SoilPolygonsResponse.model_json_schema(),
    )(meta_tool(validated_geometry_tool(get_soil_polygons_by_geometry)))
    mcp.tool(
        name="check_urban_area_exemption",
        description=(
            "Screen a project footprint against Census Bureau 2020 Urban Area boundaries (Layer 0) "
            "for preliminary statutory exemption analysis under 7 CFR § 658.2(a)."
        ),
    )(check_urban_area_exemption)
    mcp.tool(
        name="get_soil_interpretations",
        description=(
            "Retrieve component-weighted soil interpretations (such as NCCPI v3 crop productivity) "
            "from USDA NRCS Soil Data Access (SDA) for a list of map unit keys (mukeys)."
        ),
    )(get_soil_interpretations)
    mcp.tool(
        name="analyze_cdl_histogram",
        description=(
            "Compute preliminary USDA NASS Cropland Data Layer categorical histogram evidence for a Polygon or "
            "MultiPolygon AOI. Results describe recent mapped land cover only and do not establish active farming "
            "or constitute an official FPPA or LESA determination."
        ),
    )(validated_geometry_tool(analyze_cdl_histogram, _parse_cdl_geometry))
    mcp.tool(
        name="analyze_cdl_context",
        description=(
            "Compute full USDA NASS Cropland Data Layer class distributions for a validated Polygon or MultiPolygon AOI, "
            "its one-mile exterior ring, and its 30 m exterior band. Each zone reports raw class codes/names, "
            "counts/shares, vintage, coverage, status, and provenance. Results are preliminary land-cover context "
            "only; they do not assign agricultural classes, farmland status, or Criterion 2 perimeter percentages."
        ),
    )(validated_geometry_tool(analyze_cdl_context, _parse_cdl_geometry))
    mcp.tool(
        name="search_farmers_markets",
        description=(
            "Search USDA Local Food Portal Farmers Market directory listings within a radius of a WGS84 point. "
            "Returns directory context only; it does not establish current operation, active farming, or an "
            "official FPPA or LESA determination."
        ),
    )(search_farmers_markets)
    mcp.tool(
        name="analyze_corridor_fppa",
        description=(
            "Execute multi-county linear corridor FPPA screening, topological erasure of indirect staging areas, "
            "Census TIGERweb county partitioning, USDA SDA soil intersection, NASS agricultural baseline queries, "
            "composite LE calculation, sum reconciliation, and optional 7 CFR § 658.5(c) Form NRCS-CPA-106 LESA scoring. "
            "productivity_index (nccpi, csr2, cpi, or storie) selects the index used for Land Evaluation "
            "scoring; NCCPI v3 is always included per map unit as national baseline context."
        ),
        output_schema=CorridorToolResponse.model_json_schema(),
    )(meta_tool(analyze_corridor_fppa))
    register_fppa_tools(mcp)
