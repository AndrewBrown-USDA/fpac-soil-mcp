"""Offline tests for the out-of-band AOI screening route (ADR 0016).

The route runs against the real ``McpServer`` class with only its transport faked
(``connect``, ``cleanup`` and the client session), so no network call is made but the
``@mlflow.trace`` wrapper on ``McpServer.call_tool`` stays in reach of the trace tests.
Synthetic geometry only; the marker string stands in for anything that must
never reach ``chat_summary``, its text form, the error bodies or the logs.
"""

import asyncio
import importlib
import json
import logging
import re
from contextlib import contextmanager
from unittest.mock import AsyncMock, MagicMock

import httpx
import mlflow
import mlflow.genai.agent_server
import pytest
from agent_server import geo
from agent_server.agent import init_fpac_mcp_server
from agents.mcp.server import MCPServerStreamableHttp
from databricks_openai.agents import McpServer
from fastapi.testclient import TestClient
from mcp.types import CallToolResult, TextContent

MARKER = "R6-MARKER"
SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
GEOMETRY_KEYS = re.compile(r"coordinates|bbox|wkt|geom", re.IGNORECASE)


@pytest.fixture(scope="module")
def start_server():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(
            mlflow.genai.agent_server,
            "setup_mlflow_git_based_version_tracking",
            lambda *args, **kwargs: None,
        )
        return importlib.import_module("agent_server.start_server")


def _analysis() -> dict:
    return {
        "query_type": "polygon",
        "geometry_hash": f"hash-{MARKER}",
        "total_aoi_acres": 123.456,
        "coverage_status": "covered",
        "urban_screening": {
            "status": "success",
            "geometry_hash": f"hash-{MARKER}",
            "is_urban_intersected": False,
            "urban_area_names": [MARKER],
            "limitations": [MARKER],
        },
        "farmland_summary": {
            "prime_farmland_acres": 100.04,
            "prime_farmland_pct": 81.06,
            "not_prime_acres": 23.42,
            "not_prime_pct": 18.94,
            "total_fppa_protected_acres": 100.04,
            "total_fppa_protected_pct": 81.06,
        },
        "map_units": [
            {
                "mukey": str(n),
                "musym": f"S{n}",
                "muname": f"Synthetic loam {n}",
                "farmlndcl": "All areas are prime farmland" if n % 2 else "Not prime farmland",
                "areasymbol": MARKER,
                "calculated_acres": float(n),
                "percentage_of_aoi": float(n) / 2,
            }
            for n in range(1, 13)
        ],
        "tabular_csv": f"mukey,wkt\n1,{MARKER}",
        "manifest": {"geometry": MARKER, "bbox": [MARKER]},
        "source": {
            "service_name": "USDA NRCS Soil Data Access",
            "endpoint": f"https://example.invalid/{MARKER}",
            "timestamp_utc": "2026-10-30T00:00:00Z",
        },
        "limitations": [f"Echo of input {MARKER}"],
        "regulatory_notice": "Preliminary screening only; not an official FPPA determination.",
    }


def _polygons() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": SQUARE["coordinates"],
                    "note": MARKER,
                },
                "properties": {"mukey": "1", "farmlndcl": "Not prime farmland", "note": MARKER},
            }
        ],
    }


def _map_block() -> dict:
    """The browser map block (ADR 0017): an omitted descriptor, an inline farmland layer
    (from ``_polygons``) and a layer dropped by the server size cap."""

    def layer(layer_id, title, delivery, feature_collection=None, **display):
        return {
            "id": layer_id,
            "title": title,
            "delivery": delivery,
            "simplified": display.get("simplified", False),
            "simplify_tolerance_m": display.get("simplify_tolerance_m"),
            "truncated": display.get("truncated", False),
            "feature_count": display.get("feature_count"),
            "feature_collection": feature_collection,
        }

    return {
        "display_crs": "EPSG:4326",
        "bounds": [0, 0, 1, 1],
        "warnings": ["Urban context omitted: size cap."],
        "layers": [
            layer("aoi", "Area of interest", "omitted"),
            layer(
                "farmland_classes",
                "Farmland classification",
                "inline_geojson",
                _polygons(),
                simplified=True,
                simplify_tolerance_m=1.0,
                feature_count=1,
            ),
            layer("urban_context", "Urban areas", "omitted", truncated=True),
        ],
    }


DISPLAY_KEYS = ("feature_collection", "feature_count", "simplified", "simplify_tolerance_m")


def _server_map(block: dict) -> tuple[dict, dict]:
    """Split a browser block into the server's Plan 59 shape: (body ``map``, ``_meta`` entry).

    The body keeps descriptors only; a capped layer is ``{"truncated": true}`` in
    ``_meta`` (D10); a layer with no display entry stays out of ``_meta``.
    """
    body_layers, meta_layers = [], {}
    for layer in block["layers"]:
        has_display = layer["feature_collection"] is not None
        descriptor = {
            k: v for k, v in layer.items() if k not in (*DISPLAY_KEYS, "truncated", "delivery")
        }
        body_layers.append({**descriptor, "delivery": "meta_geojson" if has_display else "omitted"})
        if layer["truncated"]:
            meta_layers[layer["id"]] = {"truncated": True}
        elif has_display:
            meta_layers[layer["id"]] = {k: layer[k] for k in DISPLAY_KEYS}
    meta = {
        "display_crs": block["display_crs"],
        "bounds": block["bounds"],
        "warnings": block["warnings"],
        "layers": meta_layers,
    }
    return {"layers": body_layers}, meta


def _analysis_with_map() -> dict:
    return {**_analysis(), "map": _server_map(_map_block())[0]}


def _structured(data: dict, map_meta: dict | None = None) -> CallToolResult:
    meta = {geo.MAP_META_KEY: map_meta} if map_meta is not None else None
    return CallToolResult(content=[], structuredContent=data, isError=False, _meta=meta)


def _text(data: dict) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(data))])


class FakeMcpServer:
    """Scripted MCP behaviour behind a real ``McpServer`` (see ``_real_server``).

    Only the transport is fake: ``connect``/``cleanup`` and the client session. The
    ``databricks_openai`` ``McpServer`` class, including its ``@mlflow.trace`` wrapper
    on ``call_tool``, and the Agents SDK ``call_tool`` path stay real, so a route that
    goes through the traced method shows up in the trace tests.
    """

    def __init__(self, results=None, error: Exception | None = None):
        self.results = results or {}
        self.error = error
        self.calls: list[tuple[str, dict]] = []
        self.entered = 0
        self.exited = 0


class FakeSession:
    def __init__(self, fake: FakeMcpServer):
        self.fake = fake

    async def call_tool(self, name, arguments=None, *args, **kwargs):
        self.fake.calls.append((name, arguments))
        return self.fake.results[name]


def _real_server(fake: FakeMcpServer) -> McpServer:
    server = init_fpac_mcp_server(MagicMock(name="WorkspaceClient"))

    async def connect():
        fake.entered += 1
        if fake.error:
            raise fake.error
        server.session = FakeSession(fake)

    async def cleanup():
        fake.exited += 1
        server.session = None

    server.connect = connect
    server.cleanup = cleanup
    return server


@pytest.fixture
def fake_mcp(monkeypatch):
    def install(fake: FakeMcpServer) -> FakeMcpServer:
        monkeypatch.setattr(geo, "WorkspaceClient", lambda: object())
        monkeypatch.setattr(geo, "init_fpac_mcp_server", lambda client: _real_server(fake))
        return fake

    return install


@contextmanager
def _local_experiment(tmp_path):
    """Point MLflow at a temporary SQLite store; yields a function returning trace count."""
    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path / 'mlflow.db'}")
    try:
        experiment_id = mlflow.create_experiment("geo-screen-traces")
        mlflow.set_experiment(experiment_id=experiment_id)

        def count() -> int:
            if hasattr(mlflow, "flush_trace_async_logging"):
                mlflow.flush_trace_async_logging()
            return len(mlflow.MlflowClient().search_traces(locations=[experiment_id]))

        yield count
    finally:
        mlflow.set_tracking_uri(previous)


def _happy_server() -> FakeMcpServer:
    return FakeMcpServer(
        {geo.ANALYSIS_TOOL: _structured(_analysis_with_map(), _server_map(_map_block())[1])}
    )


def _post(start_server, body):
    client = TestClient(start_server.app)
    if isinstance(body, bytes | str):
        return client.post("/api/geo/screen", content=body)
    return client.post("/api/geo/screen", json=body)


def _keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from _keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _keys(inner)


def test_screen_route_is_registered_and_served_before_proxy(start_server, fake_mcp, monkeypatch):
    assert "/api/geo/screen" in [route.path for route in start_server.app.routes]
    send = AsyncMock(return_value=httpx.Response(200, text="proxied"))
    monkeypatch.setattr(start_server.agent_server.proxy_client, "send", send)
    fake_mcp(_happy_server())

    response = _post(start_server, {"geometry": SQUARE})

    assert response.status_code == 200
    send.assert_not_awaited()


def test_standalone_screening_app_serves_screen_without_agent_routes(fake_mcp, monkeypatch):
    monkeypatch.setenv("FPAC_LOCAL_DEV", "1")
    monkeypatch.setenv("FPAC_MCP_URL", "http://127.0.0.1:8001/mcp")
    fake_mcp(_happy_server())
    from agent_server.screening_server import create_app

    app = create_app()
    paths = [route.path for route in app.routes]
    response = TestClient(app).post("/api/geo/screen", json={"geometry": SQUARE})

    assert response.status_code == 200
    assert "/api/geo/screen" in paths
    assert "/invocations" not in paths


def test_happy_path_returns_display_and_summary(start_server, fake_mcp):
    server = fake_mcp(_happy_server())

    response = _post(start_server, {"geometry": SQUARE, "name": "My field"})
    body = response.json()

    assert response.status_code == 200
    assert set(body) == {"aoi_ref", "display", "chat_summary", "chat_summary_text"}
    assert re.fullmatch(r"aoi-[0-9a-f]{8}", body["aoi_ref"])
    assert body["chat_summary"]["aoi_ref"] == body["aoi_ref"]
    assert body["display"]["map"] == _map_block()
    assert "soil_polygons" not in body["display"]
    assert body["display"]["regulatory_notice"].startswith("Preliminary screening")
    assert geo.NON_PRIME_LIMITATION in body["display"]["regulatory_notice"]
    summary = body["chat_summary"]
    assert summary["total_aoi_acres"] == 123.5
    assert summary["farmland_classes"]["prime_farmland"] == {"acres": 100.0, "pct": 81.1}
    assert summary["urban_screening"] == {"urban_intersected": False}
    assert len(summary["map_units"]) == 10
    assert summary["map_units"][0]["acres"] == 12.0
    assert "My field" not in json.dumps(summary) + body["chat_summary_text"]
    assert body["chat_summary_text"].startswith("Map screening result (preliminary)")
    assert len(body["chat_summary_text"]) <= 2000
    assert server.calls == [(geo.ANALYSIS_TOOL, {"geojson": SQUARE, "include_map": True})]
    assert server.entered == server.exited == 1


def test_missing_mcp_notice_is_returned_as_none(start_server, fake_mcp):
    analysis = _analysis_with_map()
    del analysis["regulatory_notice"]
    fake_mcp(FakeMcpServer({geo.ANALYSIS_TOOL: _structured(analysis)}))

    body = _post(start_server, {"geometry": SQUARE}).json()

    # ADR 0016: no MCP notice means no notice; the limitation never stands in.
    assert body["display"]["regulatory_notice"] is None
    assert body["chat_summary"]["regulatory_notice"] is None
    assert "Notice:" not in body["chat_summary_text"]
    assert geo.NON_PRIME_LIMITATION not in json.dumps(body)


def test_summary_preserves_partial_status_and_unknown_class_labels():
    analysis = _analysis()
    analysis.update(status="partial", coverage_status="partial")
    analysis["map_units"] = [
        {"musym": "U1", "muname": "Unknown value", "farmlndcl": "Mystery classification"},
        {"musym": "U2", "muname": "Absent value", "farmlndcl": None},
        {"musym": "U3", "muname": "Unrecognized value", "farmlndcl": "unrecognized"},
        {"musym": "N1", "muname": "Not prime value", "farmlndcl": "Not prime farmland"},
    ]

    summary = geo.build_chat_summary(analysis, "aoi-0123abcd")
    text = geo.render_chat_summary_text(summary)

    assert summary["status"] == "partial"
    assert summary["coverage_status"] == "partial"
    assert [unit["farmlndcl"] for unit in summary["map_units"]] == [
        "Mystery classification",
        None,
        "unrecognized",
        "Not prime farmland",
    ]
    assert "Status: partial" in text
    assert geo.NON_PRIME_LIMITATION in summary["regulatory_notice"]
    assert geo.NON_PRIME_LIMITATION in text


def test_aoi_ref_is_random_per_request(start_server, fake_mcp):
    fake_mcp(_happy_server())
    first = _post(start_server, {"geometry": SQUARE}).json()["aoi_ref"]
    second = _post(start_server, {"geometry": SQUARE}).json()["aoi_ref"]
    assert first != second


def test_supplied_aoi_ref_is_used_in_response_and_summary(start_server, fake_mcp):
    fake_mcp(_happy_server())

    body = _post(start_server, {"geometry": SQUARE, "aoi_ref": "aoi-0123abcd"}).json()

    assert body["aoi_ref"] == "aoi-0123abcd"
    assert body["chat_summary"]["aoi_ref"] == "aoi-0123abcd"
    assert "AOI: aoi-0123abcd" in body["chat_summary_text"]


def test_marker_never_reaches_chat_summary(start_server, fake_mcp):
    fake_mcp(_happy_server())
    marked = {
        "type": "MultiPolygon",
        "coordinates": [SQUARE["coordinates"]],
    }

    body = _post(start_server, {"geometry": marked, "name": MARKER}).json()

    assert MARKER not in json.dumps(body["chat_summary"])
    assert MARKER not in body["chat_summary_text"]
    assert not [k for k in _keys(body["chat_summary"]) if GEOMETRY_KEYS.search(k)]


@pytest.mark.parametrize(
    "body",
    [
        {"geometry": {"type": "Point", "coordinates": [0, 0], "marker": MARKER}},
        {"geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]], "m": MARKER}},
        {"geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [0, 0]]]}, "x": MARKER},
        {"geometry": {"type": "Polygon", "coordinates": MARKER}},
        {"geometry": SQUARE, "name": MARKER * 20},
        {"geometry": SQUARE, "aoi_ref": MARKER},
        {"geometry": SQUARE, "aoi_ref": "aoi-0123ABCD"},
        {"geometry": SQUARE, "aoi_ref": 12345678},
        {"geometry": MARKER},
        f"not json {MARKER}",
    ],
)
def test_invalid_requests_return_bounded_422(start_server, fake_mcp, body):
    server = fake_mcp(_happy_server())

    response = _post(start_server, body)

    assert response.status_code == 422
    assert MARKER not in response.text
    assert server.calls == []


def test_vertex_limit_returns_422(start_server, fake_mcp, monkeypatch):
    server = fake_mcp(_happy_server())
    monkeypatch.setenv("GEO_MAX_VERTICES", "10")
    ring = [[i, 0] for i in range(10)] + [[0, 0]]

    response = _post(start_server, {"geometry": {"type": "Polygon", "coordinates": [ring]}})

    assert response.status_code == 422
    assert "10 vertices" in response.text
    assert server.calls == []


def test_default_vertex_limit_is_2000(start_server, fake_mcp):
    fake_mcp(_happy_server())
    ring = [[i, 0] for i in range(2000)] + [[0, 0]]

    response = _post(start_server, {"geometry": {"type": "Polygon", "coordinates": [ring]}})

    assert response.status_code == 422
    assert "2000 vertices" in response.text


def test_oversize_body_returns_422(start_server, fake_mcp):
    server = fake_mcp(_happy_server())
    body = json.dumps({"geometry": SQUARE, "pad": MARKER * 30000})
    assert len(body) > geo.MAX_BODY_BYTES

    response = _post(start_server, body)

    assert response.status_code == 422
    assert MARKER not in response.text
    assert server.calls == []


def test_oversize_stream_stops_before_later_chunks(start_server, fake_mcp):
    server = fake_mcp(_happy_server())
    consumed: list[str] = []

    class OversizedChunk:
        def __len__(self):
            return geo.MAX_BODY_BYTES + 1

        def __iter__(self):
            raise AssertionError("oversized chunk must not be copied")

    class ChunkedRequest:
        async def stream(self):
            yield OversizedChunk()
            consumed.append("later")
            yield MARKER.encode()

    geo_routes = importlib.import_module("agent_server.geo_routes")
    response = asyncio.run(geo_routes.geo_screen(ChunkedRequest()))

    assert response.status_code == 422
    assert json.loads(response.body) == {"detail": "Request body exceeds 256 KB."}
    assert consumed == []
    assert server.calls == []


def test_mcp_exception_returns_502_without_marker(start_server, fake_mcp, caplog):
    fake_mcp(FakeMcpServer(error=RuntimeError(f"connect failed for {MARKER}")))
    caplog.set_level(logging.DEBUG)

    response = _post(start_server, {"geometry": SQUARE})

    assert response.status_code == 502
    assert response.json() == {"error": "screening_unavailable"}
    assert MARKER not in caplog.text


def test_call_tool_exception_returns_502(start_server, fake_mcp):
    server = FakeMcpServer({})  # KeyError from call_tool
    fake_mcp(server)

    response = _post(start_server, {"geometry": SQUARE})

    assert response.status_code == 502
    assert MARKER not in response.text
    assert server.exited == 1


@pytest.mark.parametrize(
    "failing",
    [
        CallToolResult(content=[TextContent(type="text", text=MARKER)], isError=True),
        _structured({"error": f"bad input {MARKER}", "regulatory_notice": "n"}),
    ],
)
def test_tool_error_returns_display_error(start_server, fake_mcp, failing):
    fake_mcp(FakeMcpServer({geo.ANALYSIS_TOOL: failing}))

    response = _post(start_server, {"geometry": SQUARE})
    body = response.json()

    assert response.status_code == 200
    assert body["display"]["error"] == "screening_failed"
    assert body["chat_summary"]["status"] == "screening_failed"
    assert "screening failed" in body["chat_summary_text"]
    assert MARKER not in response.text


def test_untraced_target_is_the_undecorated_parent():
    # If databricks_openai or the Agents SDK change this layout, fail here rather than
    # silently tracing AOI geometry again.
    assert issubclass(McpServer, MCPServerStreamableHttp)
    assert hasattr(McpServer.call_tool, "__wrapped__")
    assert not hasattr(MCPServerStreamableHttp.call_tool, "__wrapped__")


def test_fixture_uses_the_real_mcp_server_class():
    server = _real_server(_happy_server())

    # Plan 59: the deployed client is the trace-guarded McpServer subclass.
    assert type(server).__mro__[1] is McpServer
    assert type(server).__name__ == "FpacMcpServer"


def test_screening_creates_no_traces(start_server, fake_mcp, tmp_path):
    fake = fake_mcp(_happy_server())
    with _local_experiment(tmp_path) as trace_count:
        response = _post(start_server, {"geometry": SQUARE})
        traces = trace_count()

    assert response.status_code == 200
    assert [name for name, _ in fake.calls] == [geo.ANALYSIS_TOOL]
    assert traces == 0


def test_traced_call_tool_is_seen_by_the_trace_check(tmp_path):
    """Control: the method the route avoids does create a trace in the same setup."""
    fake = _happy_server()
    server = _real_server(fake)

    async def call_traced():
        async with server as connected:
            return await connected.call_tool(geo.ANALYSIS_TOOL, {"geojson": SQUARE})

    with _local_experiment(tmp_path) as trace_count:
        asyncio.run(call_traced())
        traces = trace_count()

    assert fake.calls == [(geo.ANALYSIS_TOOL, {"geojson": SQUARE})]
    assert traces == 1


def test_debug_logs_contain_no_marker(start_server, fake_mcp, caplog):
    caplog.set_level(logging.DEBUG)
    fake_mcp(_happy_server())
    marked = {"type": "Polygon", "coordinates": SQUARE["coordinates"]}

    _post(start_server, {"geometry": marked, "name": MARKER})
    fake_mcp(FakeMcpServer({geo.ANALYSIS_TOOL: _structured({"error": MARKER})}))
    _post(start_server, {"geometry": marked})

    assert MARKER not in caplog.text


def test_summary_text_is_capped():
    analysis = _analysis()
    analysis["regulatory_notice"] = "N" * 5000
    summary = geo.build_chat_summary(analysis, "aoi-00000000")

    assert len(geo.render_chat_summary_text(summary)) <= 2000


def test_server_map_shape_has_no_display_in_body():
    body, meta = _server_map(_map_block())
    assert not set(_keys(body)) & {*DISPLAY_KEYS, "truncated", "bounds", "warnings"}
    assert '"coordinates"' not in json.dumps(body)
    assert {layer["delivery"] for layer in body["layers"]} == {"omitted", "meta_geojson"}
    assert meta["layers"]["urban_context"] == {"truncated": True}


def test_map_without_meta_is_all_omitted(start_server, fake_mcp):
    fake_mcp(FakeMcpServer({geo.ANALYSIS_TOOL: _structured(_analysis_with_map())}))
    block = _post(start_server, {"geometry": SQUARE}).json()["display"]["map"]
    assert block["display_crs"] == "EPSG:4326"
    assert block["bounds"] is None
    assert block["warnings"] == []
    assert [layer["id"] for layer in block["layers"]] == [
        "aoi",
        "farmland_classes",
        "urban_context",
    ]
    for layer in block["layers"]:
        assert layer["delivery"] == "omitted"
        assert layer["feature_collection"] is None
        assert layer["truncated"] is False


def test_map_is_null_when_result_has_no_map_block(start_server, fake_mcp):
    fake_mcp(FakeMcpServer({geo.ANALYSIS_TOOL: _structured(_analysis())}))
    body = _post(start_server, {"geometry": SQUARE}).json()
    assert body["display"]["map"] is None
    assert "soil_polygons" not in body["display"]


def test_map_block_never_reaches_chat_summary(start_server, fake_mcp):
    fake_mcp(_happy_server())
    body = _post(start_server, {"geometry": SQUARE}).json()
    assert MARKER in json.dumps(body["display"]["map"])
    assert MARKER not in json.dumps(body["chat_summary"]) + body["chat_summary_text"]
    assert not any(GEOMETRY_KEYS.search(key) for key in _keys(body["chat_summary"]))
