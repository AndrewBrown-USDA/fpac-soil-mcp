"""FastMCP application instance and factory for fpac-soil-mcp."""

import logging

import uvicorn
from fastmcp import FastMCP
from fastmcp import settings as fastmcp_settings
from fastmcp.utilities.cli import log_server_banner
from starlette.applications import Starlette

from fpac_soil_mcp.core.config import settings
from fpac_soil_mcp.mcp.prompts import register_prompts
from fpac_soil_mcp.mcp.resources import register_resources
from fpac_soil_mcp.mcp.routes import register_routes
from fpac_soil_mcp.mcp.tools import register_tools

logger = logging.getLogger(__name__)
MAX_HTTP_REQUEST_BODY_BYTES = 16 * 1024 * 1024


def create_mcp_server() -> FastMCP:
    """Create and configure the FastMCP server instance with tools, resources, prompts, and routes.

    Returns:
        Configured FastMCP instance.
    """
    server = FastMCP(
        name="fpac-soil-mcp",
        instructions=(
            "USDA FPAC Farmland Protection Policy Act (FPPA) Soil Screening MCP Server. "
            "Provides SSURGO soil map unit and farmland classification queries via USDA NRCS Soil Data Access (SDA). "
            "Outputs preliminary soil inventory data (7 CFR Part 657) with strict regulatory disclaimers."
        ),
    )

    # Register components
    register_tools(server)
    register_resources(server)
    register_prompts(server)
    register_routes(server)

    return server


def create_http_app(server: FastMCP) -> Starlette:
    """Create the Streamable HTTP app with room for a maximum-size PDF request."""
    return server.http_app(
        transport="http",
        max_request_body_size=MAX_HTTP_REQUEST_BODY_BYTES,
    )


def run_http_server(server: FastMCP, host: str, port: int) -> None:
    """Run the configured Streamable HTTP app."""
    if fastmcp_settings.show_server_banner:
        log_server_banner(server=server)
    uvicorn.run(
        create_http_app(server),
        host=host,
        port=port,
        log_level=fastmcp_settings.log_level.lower(),
        lifespan="on",
        timeout_graceful_shutdown=2,
        ws="websockets-sansio",
    )


# Default server instance for module-level import
mcp = create_mcp_server()


def main() -> None:
    """Entry point for running the FastMCP server."""
    logging.basicConfig(level=logging.INFO)
    logger.info("Starting fpac-soil-mcp server (transport=%s)...", settings.mcp_transport)

    if settings.mcp_transport.lower() == "sse":
        mcp.run(transport="sse", host=settings.mcp_host, port=settings.mcp_port)
    elif settings.mcp_transport.lower() in ("http", "streamable-http"):
        run_http_server(mcp, host=settings.mcp_host, port=settings.mcp_port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
