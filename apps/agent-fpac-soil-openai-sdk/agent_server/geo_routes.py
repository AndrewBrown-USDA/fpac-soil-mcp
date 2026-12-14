"""FastAPI routes for untraced geographic screening."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from agent_server import geo


def geo_health() -> dict[str, str]:
    """Expose a bounded probe for custom routes beside the chat proxy."""
    return {"status": "ok"}


async def _read_body(request: Request, too_large_status: int) -> bytes:
    """Read the body up to ``geo.MAX_BODY_BYTES``; stop at the first chunk over it."""
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > geo.MAX_BODY_BYTES:
            raise geo.GeoRequestError(
                too_large_status, f"Request body exceeds {geo.MAX_BODY_BYTES // 1024} KB."
            )
        body.extend(chunk)
    return bytes(body)


def _error_response(exc: geo.GeoRequestError) -> JSONResponse:
    key = "error" if exc.status_code == 502 else "detail"
    return JSONResponse({key: exc.message}, status_code=exc.status_code)


async def geo_screen(request: Request) -> JSONResponse:
    """Screen one AOI without invoking a model, tracing, or logging its body."""
    try:
        screen_request = geo.parse_screen_request(await _read_body(request, 422))
        return JSONResponse(await geo.screen_aoi(screen_request))
    except geo.GeoRequestError as exc:
        return _error_response(exc)


async def geo_corridor(request: Request) -> JSONResponse:
    """Screen one corridor out of band; never logs its body, invokes the model, or traces."""
    try:
        corridor = geo.parse_corridor_request(await _read_body(request, 413))
        return JSONResponse(await geo.screen_corridor(corridor))
    except geo.GeoRequestError as exc:
        return _error_response(exc)


async def geo_map(request: Request) -> JSONResponse:
    """Map layers for one analyze tool call; never logs its body or invokes the model."""
    try:
        tool, arguments = geo.parse_map_request(await _read_body(request, 413))
        return JSONResponse(await geo.map_for_tool(tool, arguments))
    except geo.GeoRequestError as exc:
        return _error_response(exc)


def register_screening_route(app: FastAPI) -> None:
    app.add_api_route("/api/geo/screen", geo_screen, methods=["POST"])


def register_geo_routes(app: FastAPI) -> None:
    app.add_api_route("/api/geo/health", geo_health, methods=["GET"])
    register_screening_route(app)
    app.add_api_route("/api/geo/corridor", geo_corridor, methods=["POST"])
    app.add_api_route("/api/geo/map", geo_map, methods=["POST"])
