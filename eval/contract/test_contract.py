"""T0 contract tests: the in-memory MCP surface matches manifest.yaml and keeps notices.

These tests run offline against ``fastmcp.Client(create_mcp_server())``. SDA access is
replaced with an ``httpx.MockTransport``; no test here contacts an external service.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import fastmcp
import httpx
import pytest
from common.dataset import load_gold_set
from common.matching import match_expected
from mcp.types import EmbeddedResource
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from fpac_soil_mcp.clients.sda import SDAClient, SDAQueryError
from fpac_soil_mcp.clients.tigerweb import TigerwebClient
from fpac_soil_mcp.core.authority import Provenance
from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.domain.lesa import evaluate_land_evaluation, evaluate_lesa
from fpac_soil_mcp.domain.polygon_analyzer import PolygonAnalyzer
from fpac_soil_mcp.mcp.app import create_mcp_server
from fpac_soil_mcp.models.integration import IntegrationStatus, UrbanExemptionRecord
from fpac_soil_mcp.models.lesa import MapUnitProductivityRating

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "manifest.yaml"

PRIME_FARMLAND_PAYLOAD: dict[str, Any] = {
    "Table": [
        ["mukey", "musym", "muname", "farmlndcl", "areasymbol"],
        [
            "412915",
            "MmA",
            "Miami silt loam, 0 to 2 percent slopes",
            "All areas are prime farmland",
            "IN097",
        ],
    ]
}


def parse_manifest(text: str) -> dict[str, set[str]]:
    """Return tool names, resource URIs, and prompt names declared in manifest.yaml."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        top = re.match(r"^([a-z_]+):\s*$", line)
        if top:
            current = top.group(1)
            sections.setdefault(current, [])
        elif re.match(r"^\S", line):
            current = None
        elif current is not None:
            sections[current].append(line)

    def collect(section: str, key: str) -> set[str]:
        pattern = re.compile(rf"^  - {key}: (\S+)")
        return {m.group(1) for line in sections.get(section, []) if (m := pattern.match(line))}

    return {
        "tools": collect("tools", "name"),
        "resources": collect("resources", "uri"),
        "prompts": collect("prompts", "name"),
    }


@pytest.fixture(scope="module")
def manifest() -> dict[str, set[str]]:
    return parse_manifest(MANIFEST_PATH.read_text(encoding="utf-8"))


def _sda_factory(handler: Callable[[httpx.Request], httpx.Response]) -> Callable[[], SDAClient]:
    def factory() -> SDAClient:
        return SDAClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    return factory


def _prime_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=PRIME_FARMLAND_PAYLOAD)


def _payload(result: Any) -> dict[str, Any]:
    if result.structured_content:
        return result.structured_content
    return json.loads(result.content[0].text)


_SDV_RECORDS: dict[str, dict[str, Any]] = {
    r["attributename"]: r
    for r in json.loads(
        (
            Path(__file__).resolve().parents[2]
            / "tests"
            / "fixtures"
            / "sdv_attribute_records.json"
        ).read_text(encoding="utf-8")
    )["records"]
}


def _attribute_rating_result(
    attribute_name: str,
    mukey: str,
    numeric_rating: float,
    constraints: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a gold-set scenario through the attribute_meta path (chorizon, cocropyld)."""
    client = SDAClient(max_retries=1)
    with patch.object(
        client,
        "_execute_query",
        return_value=[
            {
                "mukey": mukey,
                "areasymbol": "IL019",
                "numeric_rating": numeric_rating,
                "rated_pct": 100.0,
                "total_pct": 100.0,
            }
        ],
    ):
        return client.get_productivity_ratings(
            [mukey],
            attribute_meta=_SDV_RECORDS[attribute_name],
            constraints=constraints,
        )[0]


def _rating_result(index_type: str, mukey: str, numeric_rating: float) -> dict[str, Any]:
    client = SDAClient(max_retries=1)
    with patch.object(
        client,
        "_execute_query",
        return_value=[
            {
                "mukey": mukey,
                "areasymbol": "IL019",
                "numeric_rating": numeric_rating,
                "rated_pct": 100.0,
                "total_pct": 100.0,
            }
        ],
    ):
        return client.get_productivity_ratings([mukey], index_type=index_type)[0]


def _partial_land_evaluation() -> dict[str, Any]:
    summary = evaluate_land_evaluation(
        [
            MapUnitProductivityRating(
                mukey="rated",
                raw_rating=0.8,
                normalized_relative_rating=0.8,
                is_rated=True,
            ),
            MapUnitProductivityRating(
                mukey="unrated",
                raw_rating=None,
                normalized_relative_rating=None,
                is_rated=False,
            ),
        ],
        acreages={"rated": 60.0, "unrated": 40.0},
    )
    return summary.model_dump(mode="json")


def _gold_scenario(case_id: str) -> dict[str, Any]:
    if case_id == "strategy-cointerp":
        return _rating_result("nccpi", "1", 0.8)
    if case_id == "strategy-mapunit":
        return _rating_result("csr2", "2", 96.0)
    if case_id == "strategy-component":
        return _rating_result("cpi", "3", 71.004)
    if case_id == "strategy-chorizon":
        return _attribute_rating_result(
            "Available Water Storage",
            "4",
            15.5,
        )
    if case_id == "strategy-cocropyld":
        return _attribute_rating_result(
            "Yields of Non-Irrigated Crops (Component)",
            "5",
            145.0,
            constraints={"cropname": "Corn"},
        )
    if case_id == "multi-county-selected-property":
        client = SDAClient(max_retries=1)
        with patch.object(
            client,
            "_execute_query",
            side_effect=[
                [
                    {
                        "mukey": "4",
                        "areasymbol": "IL019",
                        "numeric_rating": 0.8,
                        "rated_pct": 100.0,
                        "total_pct": 100.0,
                    }
                ],
                [
                    {
                        "mukey": "5",
                        "areasymbol": "IN097",
                        "numeric_rating": 0.7,
                        "rated_pct": 100.0,
                        "total_pct": 100.0,
                    }
                ],
                [{"max_county_rating": 0.933}],
                [{"max_county_rating": 0.812}],
            ],
        ):
            ratings = [
                client.get_productivity_ratings(["4"], index_type="nccpi")[0],
                client.get_productivity_ratings(["5"], index_type="nccpi")[0],
            ]
            maxima = {
                "IL019": client.get_county_max_productivity_rating("IL019", "nccpi"),
                "IN097": client.get_county_max_productivity_rating("IN097", "nccpi"),
            }
        return {"ratings": ratings, "county_maxima": maxima}
    if case_id == "partial-rated-coverage":
        return _partial_land_evaluation()
    if case_id == "urban-partial-overlap":
        from fpac_soil_mcp.spatial.geometry import calculate_acreage, parse_geojson_geometry

        geometry = parse_geojson_geometry(
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-93.65, 42.02],
                        [-93.63, 42.02],
                        [-93.63, 42.04],
                        [-93.65, 42.04],
                        [-93.65, 42.02],
                    ]
                ],
            }
        )
        total_acres = calculate_acreage(geometry)
        urban = UrbanExemptionRecord(
            status=IntegrationStatus.SUCCESS,
            geometry_hash="sha256:" + "a" * 64,
            provenance=Provenance(
                source_name="US Census Bureau TIGERweb",
                source_reference="https://tigerweb.geo.census.gov/",
                timestamp_utc=datetime.now(UTC),
                method_version="1.0.0",
                configuration_version="1.0.0",
            ),
            is_urban_intersected=True,
            screened_acreage=25.0,
        )
        sda = MagicMock(spec=SDAClient)
        sda.base_url = "https://sdmdataaccess.nrcs.usda.gov/Tabular/post.rest"
        sda.get_spatial_intersection.return_value = [
            {
                "mukey": "rated",
                "areasymbol": "IL019",
                "area_ac": total_acres * 0.6,
                "farmlndcl": "All areas are prime farmland",
            },
            {
                "mukey": "unrated",
                "areasymbol": "IL019",
                "area_ac": total_acres * 0.4,
                "farmlndcl": "Not prime farmland",
            },
        ]
        sda.get_interpretations.return_value = [
            {"mukey": "rated", "numeric_rating": 0.8, "rating_class": "High"}
        ]
        sda.get_county_max_productivity_rating.return_value = 1.0
        tigerweb = MagicMock(spec=TigerwebClient)
        tigerweb.check_urban_exemption_with_geometries.return_value = (urban, [])
        tigerweb.get_perimeter_evidence.return_value = {"evidence_status": "unavailable"}
        response = PolygonAnalyzer(sda, tigerweb).analyze_polygon(geometry)
        return response.model_dump(mode="json")
    if case_id == "missing-subjective-inputs":
        return evaluate_lesa(
            project_name="Gold-set missing inputs",
            land_evaluation=90.0,
            site_assessment=None,
        ).model_dump(mode="json")
    if case_id == "upstream-failure":
        with httpx.Client(
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(503, text="Service Unavailable")
            )
        ) as http_client:
            client = SDAClient(max_retries=1, http_client=http_client)
            try:
                client.get_productivity_ratings(["6"], index_type="nccpi")
            except SDAQueryError as exc:
                return {
                    "error": {"type": type(exc).__name__},
                    "rating": None,
                }
        raise AssertionError("The mocked SDA failure did not raise SDAQueryError.")
    raise AssertionError(f"Unknown gold-set case: {case_id}")


def test_manifest_parser_reads_expected_counts(manifest: dict[str, set[str]]) -> None:
    assert len(manifest["tools"]) == 14
    assert len(manifest["resources"]) == 4
    assert len(manifest["prompts"]) == 4


def test_manifest_parser_detects_a_missing_tool(manifest: dict[str, set[str]]) -> None:
    trimmed = "\n".join(
        line
        for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines()
        if line != "  - name: list_farmland_classes"
    )
    assert parse_manifest(trimmed)["tools"] != manifest["tools"]


async def test_server_surface_matches_manifest(manifest: dict[str, set[str]]) -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        tools = {tool.name for tool in await client.list_tools()}
        resources = {str(resource.uri) for resource in await client.list_resources()}
        prompts = {prompt.name for prompt in await client.list_prompts()}

    assert tools == manifest["tools"]
    assert resources == manifest["resources"]
    assert prompts == manifest["prompts"]


async def test_every_tool_exposes_an_input_schema() -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        tools = await client.list_tools()

    for tool in tools:
        assert isinstance(tool.input_schema, dict) and tool.input_schema, tool.name


async def test_productivity_selectors_publish_exact_lowercase_enum() -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        tools = await client.list_tools()
    selectors = {
        tool.name: tool.input_schema["properties"]["productivity_index"]
        for tool in tools
        if "productivity_index" in tool.input_schema["properties"]
    }
    assert set(selectors) == {
        "analyze_farmland_by_polygon",
        "analyze_corridor_fppa",
        "calculate_preliminary_lesa",
    }
    for selector in selectors.values():
        assert selector["enum"] == ["nccpi", "csr2", "cpi", "storie"]
        assert selector["default"] == "nccpi"


@pytest.mark.parametrize("index", ["NCCPI", "CSR2", "corn", " nccpi ", "unsupported"])
@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("analyze_farmland_by_polygon", {"geojson": {}}),
        ("analyze_corridor_fppa", {"centerline": {}, "buffer_distance": 10}),
        ("calculate_preliminary_lesa", {"project_name": "Synthetic", "geometry": {}}),
    ],
)
async def test_noncanonical_selectors_fail_before_tool_execution(
    index: str, tool: str, arguments: dict[str, Any]
) -> None:
    with (
        patch("fpac_soil_mcp.mcp.tools.spatial_analysis_tools.PolygonAnalyzer") as polygon,
        patch("fpac_soil_mcp.mcp.tools.spatial_analysis_tools.CorridorAnalyzer") as corridor,
        patch("fpac_soil_mcp.mcp.tools.lesa_tools.PolygonAnalyzer") as lesa,
    ):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(
                tool, {**arguments, "productivity_index": index}, raise_on_error=False
            )
    assert result.is_error
    polygon.assert_not_called()
    corridor.assert_not_called()
    lesa.assert_not_called()


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("analyze_farmland_by_polygon", {}),
        ("get_soil_polygons_by_geometry", {}),
        ("analyze_cdl_context", {}),
        (
            "analyze_cdl_histogram",
            {"product_vintage": "2025", "qualifying_class_values": [1]},
        ),
    ],
)
@pytest.mark.parametrize(
    "geometry",
    [
        {"type": "Point", "coordinates": [0, 0]},
        {"type": "Polygon", "coordinates": []},
        "not GeoJSON",
    ],
)
async def test_invalid_polygon_requests_are_mcp_errors_before_upstream_calls(
    tool_name: str, arguments: dict[str, Any], geometry: Any
) -> None:
    with (
        patch("fpac_soil_mcp.mcp.tools.spatial_analysis_tools.PolygonAnalyzer") as analyzer,
        patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient") as sda,
        patch("fpac_soil_mcp.mcp.tools.cdl_tools._get_cdl_client") as cdl,
    ):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(
                tool_name, {**arguments, "geojson": geometry}, raise_on_error=False
            )

    assert result.is_error
    assert result.structured_content is None
    analyzer.assert_not_called()
    sda.assert_not_called()
    cdl.assert_not_called()


@pytest.mark.parametrize(
    "invalid_arguments",
    [
        {"product_vintage": ""},
        {"product_vintage": "   "},
        {"qualifying_class_values": []},
        {"qualifying_class_values": [-1]},
        {"nodata_class_values": [-1]},
    ],
)
async def test_invalid_cdl_histogram_parameters_fail_before_upstream_calls(
    invalid_arguments: dict[str, Any],
) -> None:
    arguments = {
        "geojson": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
        },
        "product_vintage": "2025",
        "qualifying_class_values": [1],
        **invalid_arguments,
    }
    with patch("fpac_soil_mcp.mcp.tools.cdl_tools._get_cdl_client") as cdl:
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(
                "analyze_cdl_histogram", arguments, raise_on_error=False
            )
    assert result.is_error
    cdl.assert_not_called()


async def test_public_tool_metadata_is_complete_and_action_oriented() -> None:
    expected = {
        "populate_draft_form",
        "analyze_cdl_histogram",
        "analyze_cdl_context",
        "get_farmland_classification_by_point",
        "get_farmland_classification_by_mukey",
        "analyze_farmland_by_polygon",
        "calculate_preliminary_lesa",
        "get_soil_polygons_by_geometry",
        "check_urban_area_exemption",
        "get_soil_interpretations",
        "analyze_corridor_fppa",
        "explain_fppa_screening_scope",
        "list_farmland_classes",
        "search_farmers_markets",
    }
    action_starts = (
        "populate",
        "query",
        "execute",
        "calculate",
        "compute",
        "retrieve",
        "screen",
        "provides",
        "list",
        "search",
    )
    async with fastmcp.Client(create_mcp_server()) as client:
        tools = await client.list_tools()

    assert {tool.name for tool in tools} == expected
    for tool in tools:
        assert tool.description and tool.description.strip(), tool.name
        assert tool.description.strip().lower().startswith(action_starts), tool.name


def _draft_form_template() -> dict[str, str]:
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.acroForm.textfield(name="ProjectName", x=50, y=700, width=240)
    pdf.acroForm.textfield(name="LE", x=50, y=650, width=240)
    pdf.acroForm.textfield(name="SA", x=50, y=600, width=240)
    pdf.showPage()
    pdf.save()
    return {
        "media_type": "application/pdf",
        "content_base64": base64.b64encode(stream.getvalue()).decode("ascii"),
    }


def _draft_form_arguments(form_type: str = "AD-1006") -> dict[str, Any]:
    return {
        "form_type": form_type,
        "template": _draft_form_template(),
        "metadata": {
            "project_name": "Synthetic project",
            "agency": "Example agency",
            "project_type": "site" if form_type == "AD-1006" else "corridor",
            "county": "Example county",
            "state": "CO",
        },
        "mapping": {
            "schema_version": "1.0",
            "template_id": "synthetic-template",
            "template_revision": "test-revision",
            "mappings": [
                {
                    "semantic_key": "project_name",
                    "pdf_field_name": "ProjectName",
                    "required": True,
                }
            ],
        },
        "inputs_confirmed": True,
    }


async def test_draft_form_public_schema_describes_typed_input_and_metadata_output() -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        tool = next(
            item for item in await client.list_tools() if item.name == "populate_draft_form"
        )

    input_schema = tool.input_schema
    assert {"form_type", "template", "metadata", "mapping", "inputs_confirmed"} <= set(
        input_schema["properties"]
    )
    assert input_schema["properties"]["template"]["properties"]["media_type"]["const"] == (
        "application/pdf"
    )
    assert {
        "schema_version",
        "template_id",
        "template_revision",
        "mappings",
    } <= set(input_schema["properties"]["mapping"]["properties"])
    assert "inputs_confirmed" in input_schema["required"]
    assert tool.output_schema["type"] == "object"
    assert "artifact_sha256" in tool.output_schema["properties"]
    assert "pdf_base64" not in tool.output_schema["properties"]


@pytest.mark.parametrize("form_type", ["AD-1006", "NRCS-CPA-106"])
async def test_draft_form_contract_returns_embedded_pdf_and_metadata(form_type: str) -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool("populate_draft_form", _draft_form_arguments(form_type))

    assert not result.is_error
    assert result.structured_content["schema_version"] == "1.0"
    assert result.structured_content["form_type"] == form_type
    assert result.structured_content["inputs_confirmed"] is True
    assert "pdf_base64" not in result.structured_content
    resource = next(block for block in result.content if isinstance(block, EmbeddedResource))
    assert resource.resource.mime_type == "application/pdf"
    assert base64.b64decode(resource.resource.blob).startswith(b"%PDF-")


async def test_draft_form_contract_reports_missing_required_and_optional_values() -> None:
    arguments = _draft_form_arguments()
    arguments["mapping"]["mappings"].extend(
        [
            {"semantic_key": "le_score", "pdf_field_name": "LE", "required": True},
            {"semantic_key": "sa_score", "pdf_field_name": "SA", "required": False},
        ]
    )

    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool("populate_draft_form", arguments)

    assert not result.is_error
    assert result.structured_content["missing_required_semantic_keys"] == ["le_score"]
    assert result.structured_content["missing_optional_semantic_keys"] == ["sa_score"]
    resource = next(block for block in result.content if isinstance(block, EmbeddedResource))
    reader = PdfReader(BytesIO(base64.b64decode(resource.resource.blob)))
    fields = reader.get_fields()
    assert fields["LE"].get("/V") in (None, "")
    assert fields["SA"].get("/V") in (None, "")


@pytest.mark.parametrize(
    "change",
    [
        lambda args: args.update(inputs_confirmed=False),
        lambda args: args.pop("inputs_confirmed"),
        lambda args: args["template"].update(media_type="application/octet-stream"),
        lambda args: args["mapping"]["mappings"][0].update(semantic_key="unknown_key"),
    ],
)
async def test_draft_form_contract_rejects_bad_attestation_or_inputs(change) -> None:
    arguments = _draft_form_arguments()
    change(arguments)
    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool("populate_draft_form", arguments, raise_on_error=False)
    assert result.is_error


async def test_scope_tool_carries_regulatory_notice() -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool("explain_fppa_screening_scope", {})

    assert not result.is_error
    assert _payload(result)["regulatory_notice"] == REGULATORY_NOTICE


async def test_farmland_class_listing_cites_its_authority() -> None:
    # Reference listing (not a soil query): FarmlandClassListResponse has no notice field.
    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool("list_farmland_classes", {})

    payload = _payload(result)
    assert not result.is_error
    assert payload["authority"]
    assert payload["classes"]


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("get_farmland_classification_by_point", {"latitude": 39.7684, "longitude": -86.1581}),
        ("get_farmland_classification_by_mukey", {"mukey": "412915"}),
    ],
)
async def test_soil_queries_carry_regulatory_notice(
    tool_name: str, arguments: dict[str, Any]
) -> None:
    with patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient", _sda_factory(_prime_handler)):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(tool_name, arguments)

    payload = _payload(result)
    assert not result.is_error
    assert payload["coverage_status"] == "covered"
    assert payload["map_units"][0]["mukey"] == "412915"
    assert payload["regulatory_notice"] == REGULATORY_NOTICE


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        ("get_farmland_classification_by_point", {"latitude": 999, "longitude": -93.0}),
        ("get_farmland_classification_by_mukey", {"mukey": "-5"}),
        ("get_farmland_classification_by_mukey", {"mukey": "abc"}),
    ],
)
async def test_invalid_inputs_return_structured_errors(
    tool_name: str, arguments: dict[str, Any]
) -> None:
    requests: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(500)

    with patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient", _sda_factory(record)):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(tool_name, arguments, raise_on_error=False)

    assert requests == [], "invalid input must be rejected before any SDA request"
    if result.is_error:
        return
    payload = _payload(result)
    assert payload["coverage_status"] == "error"
    assert payload["error"] is not None
    assert payload["map_units"] == []
    assert any(item.startswith("Query error:") for item in payload["limitations"])
    assert payload["regulatory_notice"] == REGULATORY_NOTICE


@pytest.mark.parametrize(
    ("tool_name", "arguments"),
    [
        (
            "get_farmland_classification_by_point",
            {"latitude": 10, "longitude": 20, "unexpected": True},
        ),
        (
            "get_soil_interpretations",
            {"mukeys": ["412915"], "aggregation_method": "Unknown"},
        ),
        (
            "calculate_preliminary_lesa",
            {
                "project_name": "contract test",
                "geometry": {"type": "Polygon", "coordinates": []},
                "site_assessment_inputs": {"criteria_inputs": {"13": {"awarded_points": 2}}},
            },
        ),
        (
            "analyze_corridor_fppa",
            {
                "centerline": "LINESTRING (-93.5 42.0, -93.4 42.1)",
                "buffer_distance": 50,
                "alternatives": [
                    {
                        "alternative_id": "Alt A",
                        "centerline": "LINESTRING (-93.6 42.0, -93.5 42.1)",
                        "unexpected": True,
                    }
                ],
            },
        ),
        (
            "calculate_preliminary_lesa",
            {
                "project_name": "contract test",
                "geometry": {"type": "Polygon", "coordinates": []},
                "site_assessment_inputs": {
                    "criteria_inputs": {"1": {"awarded_points": 2, "unexpected": True}}
                },
            },
        ),
    ],
)
async def test_malformed_nested_unknown_and_enum_inputs_are_rejected(
    tool_name: str, arguments: dict[str, Any]
) -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        result = await client.call_tool(tool_name, arguments, raise_on_error=False)

    assert result.is_error


INTERP_ROWS: list[dict[str, Any]] = [
    {"mukey": "412850", "numeric_rating": "0.72"},
    {"mukey": "412851", "numeric_rating": "0.592"},
]


async def test_soil_interpretations_list_result_is_wrapped_not_an_error() -> None:
    """A list of rating rows reaches MCP clients as structured ``{"result": [...]}``."""
    sda = MagicMock()
    sda.return_value.get_interpretations.return_value = INTERP_ROWS
    with patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient", sda):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(
                "get_soil_interpretations", {"mukeys": ["412850", "412851"]}, raise_on_error=False
            )

    assert not result.is_error, result.content
    assert result.structured_content == {"result": INTERP_ROWS}
    assert result.data == INTERP_ROWS


async def test_soil_interpretations_upstream_error_is_wrapped_not_an_error() -> None:
    sda = MagicMock()
    sda.return_value.base_url = "https://sda.example.test/query"
    sda.return_value.get_interpretations.side_effect = SDAQueryError("service unavailable")
    with patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient", sda):
        async with fastmcp.Client(create_mcp_server()) as client:
            result = await client.call_tool(
                "get_soil_interpretations", {"mukeys": ["412850"]}, raise_on_error=False
            )

    assert not result.is_error, result.content
    payload = result.structured_content["result"]
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "upstream_error"


async def test_regulatory_notice_resource_cites_parts_657_and_658() -> None:
    async with fastmcp.Client(create_mcp_server()) as client:
        contents = await client.read_resource("fppa://regulatory-notice")

    text = "\n".join(getattr(item, "text", "") for item in contents)
    assert "7 CFR Part 657" in text
    assert "7 CFR Part 658" in text


def test_phase4_gold_set_is_registered_as_deterministic_contract() -> None:
    cases = load_gold_set()
    assert len(cases) >= 8
    assert {case["status"] for case in cases} == {"covered", "indeterminate", "error"}
    assert all(case["deterministic"] is True for case in cases)


def test_phase4_gold_set_expectations_match_production_scenarios() -> None:
    for case in load_gold_set():
        actual = _gold_scenario(case["id"])
        for expected in case["expectations"]:
            matched, detail = match_expected(actual, expected)
            assert matched, f"{case['id']}: {detail}"
