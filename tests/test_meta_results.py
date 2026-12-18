"""Issue #117 guard: map display geometry travels in result ``_meta``, never in the body.

Every call goes through ``fastmcp.Client(create_mcp_server())``, so the client
validates ``structuredContent`` against each tool's explicit output schema.
SDA, TIGERweb and NASS are synthetic (the fakes in ``test_map_tool_contracts``).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastmcp import Client
from shapely.geometry import box

from fpac_soil_mcp.clients.sda import SDAClientError
from fpac_soil_mcp.core.constants import REGULATORY_NOTICE
from fpac_soil_mcp.domain.corridor_analyzer import CorridorAnalyzer
from fpac_soil_mcp.domain.polygon_analyzer import PolygonAnalyzer
from fpac_soil_mcp.mcp.app import create_mcp_server
from fpac_soil_mcp.models.map import MAP_META_KEY
from fpac_soil_mcp.spatial.geometry import calculate_acreage
from tests.test_map_tool_contracts import CENTERLINE, POLYGON, _nass, _sda, _tiger

DISPLAY_KEYS = {"coordinates", "feature_collection", "bounds"}
# Per-call clock values (e.g. source.timestamp_utc, manifest.generated_at_utc).
CLOCK_KEY_PARTS = ("timestamp", "generated_at")
OUR_META_PREFIX = "gov.usda.fpac-soil/"


def _failing_sda() -> MagicMock:
    sda = _sda()
    sda.get_spatial_intersection.side_effect = SDAClientError("synthetic failure")
    return sda


def _rating_failure_sda() -> MagicMock:
    sda = _sda()
    sda.get_interpretations.side_effect = SDAClientError("synthetic rating failure")
    sda.get_productivity_ratings.side_effect = SDAClientError("synthetic rating failure")
    return sda


def _partial_sda() -> MagicMock:
    sda = _sda()
    spatial = sda.get_spatial_intersection.side_effect
    calls = 0

    def one_failure(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise SDAClientError("synthetic county failure")
        return spatial(*args, **kwargs)

    sda.get_spatial_intersection.side_effect = one_failure
    return sda


def _two_county_tiger() -> MagicMock:
    tiger = _tiger()

    def partition(geometry_input, counties=None, **kwargs):
        return [
            {
                "state_fips": "99",
                "county_fips": county,
                "county_name": county,
                "state_name": "ZZ",
                "geometry": geometry_input.intersection(bounds),
                "calculated_acres": calculate_acreage(geometry_input.intersection(bounds)),
            }
            for county, bounds in (
                ("001", box(-1, -1, 0.005, 1)),
                ("003", box(0.005, -1, 1, 1)),
            )
        ]

    tiger.partition_geometry_by_counties.side_effect = partition
    return tiger


# (case id, tool, arguments, SDA factory)
CASES: list[tuple[str, str, dict[str, Any], Callable[[], MagicMock]]] = [
    ("polygon", "analyze_farmland_by_polygon", {"geojson": POLYGON}, _sda),
    ("polygon_sda_error", "analyze_farmland_by_polygon", {"geojson": POLYGON}, _failing_sda),
    (
        "polygon_rating_error",
        "analyze_farmland_by_polygon",
        {"geojson": POLYGON},
        _rating_failure_sda,
    ),
    (
        "corridor",
        "analyze_corridor_fppa",
        {"centerline": CENTERLINE, "buffer_distance": 50.0, "buffer_units": "meters"},
        _sda,
    ),
    (
        "corridor_county_sda_error",
        "analyze_corridor_fppa",
        {"centerline": CENTERLINE, "buffer_distance": 50.0, "buffer_units": "meters"},
        _failing_sda,
    ),
    (
        "corridor_partial_error",
        "analyze_corridor_fppa",
        {"centerline": CENTERLINE, "buffer_distance": 50.0, "buffer_units": "meters"},
        _partial_sda,
    ),
    ("soil_polygons", "get_soil_polygons_by_geometry", {"geojson": POLYGON}, _sda),
    (
        "soil_polygons_validation_error",
        "get_soil_polygons_by_geometry",
        {"geojson": {"type": "Point", "coordinates": [0.0, 0.0]}},
        _sda,
    ),
    (
        "soil_polygons_sda_error",
        "get_soil_polygons_by_geometry",
        {"geojson": POLYGON},
        _failing_sda,
    ),
]


@pytest.fixture(params=CASES, ids=[case[0] for case in CASES])
def case(request: pytest.FixtureRequest) -> Iterator[tuple[str, str, dict[str, Any]]]:
    case_id, tool, arguments, sda = request.param
    with (
        patch(
            "fpac_soil_mcp.mcp.tools.spatial_analysis_tools.PolygonAnalyzer",
            side_effect=lambda: PolygonAnalyzer(sda_client=sda(), tigerweb_client=_tiger()),
        ),
        patch(
            "fpac_soil_mcp.mcp.tools.spatial_analysis_tools.CorridorAnalyzer",
            side_effect=lambda: CorridorAnalyzer(
                sda_client=sda(), tigerweb_client=_tiger(), nass_client=_nass()
            ),
        ),
        patch("fpac_soil_mcp.mcp.tools.soil_lookup_tools.SDAClient", side_effect=sda),
    ):
        if case_id == "corridor_partial_error":
            with patch(
                "fpac_soil_mcp.mcp.tools.spatial_analysis_tools.CorridorAnalyzer",
                side_effect=lambda: CorridorAnalyzer(
                    sda_client=sda(), tigerweb_client=_two_county_tiger(), nass_client=_nass()
                ),
            ):
                yield case_id, tool, arguments
        else:
            yield case_id, tool, arguments


def _call_both(tool: str, arguments: dict[str, Any]) -> dict[bool, Any]:
    async def run() -> dict[bool, Any]:
        async with Client(create_mcp_server()) as client:
            # 1. The client validates structuredContent against the output schema.
            return {
                flag: await client.call_tool(
                    tool, {**arguments, "include_map": flag}, raise_on_error=False
                )
                for flag in (False, True)
            }

    return asyncio.run(run())


def _keys(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _keys(value)
    elif isinstance(node, list):
        for item in node:
            yield from _keys(item)


def _without_features(tool: str, body: dict[str, Any]) -> dict[str, Any]:
    # D2: get_soil_polygons_by_geometry keeps its top-level features in the body.
    if tool == "get_soil_polygons_by_geometry":
        return {key: value for key, value in body.items() if key != "features"}
    return body


def _normalized(body: dict[str, Any]) -> dict[str, Any]:
    """Drop per-call timestamps and the one field that differs by flag."""

    def strip(node: Any) -> Any:
        if isinstance(node, dict):
            return {
                key: strip(value)
                for key, value in node.items()
                if not any(part in key for part in CLOCK_KEY_PARTS) and key != "delivery"
            }
        if isinstance(node, list):
            return [strip(item) for item in node]
        return node

    return strip(body)


def test_display_geometry_only_in_meta(case) -> None:
    case_id, tool, arguments = case
    results = _call_both(tool, arguments)

    if case_id == "soil_polygons_validation_error":
        assert all(result.is_error for result in results.values())
        assert all(result.structured_content is None for result in results.values())
        return

    for flag, result in results.items():
        assert not result.is_error
        body = result.structured_content
        assert isinstance(body, dict)
        assert body["regulatory_notice"] == REGULATORY_NOTICE
        if case_id == "polygon_sda_error":
            assert body["coverage_status"] == "error"
            assert body["manifest"]["land_evaluation"]["coverage_status"] == "error"
            assert body["map_units"] == []
            assert any("synthetic failure" in line for line in body["limitations"])
        elif case_id == "polygon_rating_error":
            assert body["coverage_status"] in {"covered", "partial"}
            assert body["manifest"]["land_evaluation"]["coverage_status"] == "error"
            assert body["map_units"]
            assert all(unit["productivity_rating"] is None for unit in body["map_units"])
            assert all(
                unit["productivity_coverage_status"] == "error" for unit in body["map_units"]
            )
        elif case_id == "corridor_partial_error":
            failed, successful = body["county_segments"]
            assert failed["coverage_status"] == "error"
            assert failed["map_units"] == []
            assert successful["coverage_status"] != "error"
            assert successful["map_units"]
            assert body["reconciliation_summary"]["productivity_coverage_status"] == "error"
            assert any("synthetic county failure" in line for line in body["limitations"])
        elif case_id == "corridor_county_sda_error":
            assert all(segment["coverage_status"] == "error" for segment in body["county_segments"])
        assert len(result.content) == 1
        text = json.loads(result.content[0].text)
        assert text == body
        # 2. No display data in the model-visible body or text.
        for payload in (body, text):
            leaked = DISPLAY_KEYS & set(_keys(_without_features(tool, payload)))
            assert not leaked, (case_id, flag, leaked)
        delivery = {layer["delivery"] for layer in body["map"]["layers"]}
        assert delivery <= {"meta_geojson", "omitted"}
        if not flag:
            assert delivery == {"omitted"}

        # 4. Our _meta key only with include_map=true; other keys are not ours.
        meta = result.meta or {}
        assert (MAP_META_KEY in meta) is (flag and "meta_geojson" in delivery)
        assert not [k for k in meta if k.startswith(OUR_META_PREFIX) and k != MAP_META_KEY]

    # The happy paths must actually deliver a display when asked.
    if not case_id.endswith("_error"):
        assert MAP_META_KEY in (results[True].meta or {})
        display = results[True].meta[MAP_META_KEY]
        assert "coordinates" in json.dumps(display)

    # 3. The body is the same across flags except map.layers[].delivery.
    off, on = (results[flag].structured_content for flag in (False, True))
    assert _normalized(off) == _normalized(on)

    # 5. Numbers and hashes are equal across flags.
    for key in (
        "geometry_hash",
        "total_aoi_acres",
        "total_acres",
        "tabular_csv",
        "farmland_summary",
        "impact_breakdown",
        "reconciliation_summary",
        "properties",
        "coverage_status",
    ):
        assert off.get(key) == on.get(key), key
