"""MCP tools for the USDA Local Food Portal Farmers Market directory."""

from __future__ import annotations

from fpac_soil_mcp.clients.farmers_market import FarmersMarketClient
from fpac_soil_mcp.models.integration import FarmersMarketSearchResponse


def search_farmers_markets(
    longitude: float,
    latitude: float,
    radius_miles: float,
) -> FarmersMarketSearchResponse:
    """Search Farmers Market directory listings near a WGS84 coordinate.

    Radius must be greater than zero and at most 100 miles. Results are directory
    context only and do not establish current operation or an official FPPA/LESA result.
    """
    return FarmersMarketClient().search_nearby(longitude, latitude, radius_miles)
