"""USDA Local Food Portal Farmers Market directory client."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx

from fpac_soil_mcp.clients.http import (
    HttpRequestError,
    HttpStatusError,
    execute_http_request_with_retry,
)
from fpac_soil_mcp.core.authority import Provenance
from fpac_soil_mcp.core.config import settings
from fpac_soil_mcp.models.integration import (
    FarmersMarketListing,
    FarmersMarketSearchResponse,
    IntegrationStatus,
)

logger = logging.getLogger(__name__)


class _RedactApiKeyFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                arg.copy_remove_param("apikey")
                if isinstance(arg, httpx.URL) and "apikey" in arg.params
                else arg
                for arg in record.args
            )
        return True


# HTTPX logs request URLs before the client can sanitize response errors.
logging.getLogger("httpx").addFilter(_RedactApiKeyFilter())


class FarmersMarketClient:
    """Client for coordinate-radius searches in the USDA Farmers Market directory."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.usda_local_food_api_key
        self.base_url = (base_url or settings.usda_local_food_base_url).rstrip("/")
        self.timeout = timeout or settings.request_timeout_seconds
        self._http_client = http_client

    def search_nearby(
        self,
        longitude: float,
        latitude: float,
        radius_miles: float,
    ) -> FarmersMarketSearchResponse:
        """Find directory listings within the requested radius of a WGS84 point."""
        if not -180 <= longitude <= 180:
            raise ValueError("longitude must be between -180 and 180 degrees.")
        if not -90 <= latitude <= 90:
            raise ValueError("latitude must be between -90 and 90 degrees.")
        if not 0 < radius_miles <= 100:
            raise ValueError("radius_miles must be greater than 0 and no greater than 100.")

        now = datetime.now(UTC)
        provenance = Provenance(
            source_name="USDA Local Food Portal Farmers Market Directory",
            source_reference=self.base_url,
            timestamp_utc=now,
            method_version="farmers-market-api-v1",
            configuration_version="coordinate_radius",
        )

        if not settings.usda_local_food_enabled:
            return self._unavailable(
                longitude,
                latitude,
                radius_miles,
                provenance,
                "USDA Local Food Portal integration is disabled (USDA_LOCAL_FOOD_ENABLED=False).",
            )
        if not (self.api_key and self.api_key.strip()):
            return self._unavailable(
                longitude,
                latitude,
                radius_miles,
                provenance,
                "USDA Local Food Portal API key (USDA_LOCAL_FOOD_API_KEY) is not configured.",
            )

        try:
            response = execute_http_request_with_retry(
                "GET",
                f"{self.base_url}/",
                params={
                    "apikey": self.api_key.strip(),
                    "x": longitude,
                    "y": latitude,
                    "radius": radius_miles,
                },
                headers={"User-Agent": "Mozilla/5.0 (compatible; FPAC-Soil-MCP/0.7.0)"},
                timeout=self.timeout,
                client=self._http_client,
            )
            payload: Any = response.json()
            if isinstance(payload, dict):
                payload = payload.get("data")
            if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
                return self._error(
                    longitude,
                    latitude,
                    radius_miles,
                    provenance,
                    "Farmers Market API returned an invalid listing response.",
                )
            listings = [FarmersMarketListing.model_validate(item) for item in payload]
            return FarmersMarketSearchResponse(
                status=IntegrationStatus.SUCCESS,
                longitude=longitude,
                latitude=latitude,
                radius_miles=radius_miles,
                listings=listings,
                provenance=provenance,
            )
        except HttpStatusError as exc:
            logger.warning("Farmers Market API request failed with HTTP %s", exc.status_code)
            return self._error(
                longitude,
                latitude,
                radius_miles,
                provenance,
                f"Farmers Market API request failed with HTTP {exc.status_code}.",
            )
        except (HttpRequestError, ValueError, TypeError) as exc:
            logger.warning("Farmers Market API request failed (%s)", type(exc).__name__)
            return self._error(
                longitude,
                latitude,
                radius_miles,
                provenance,
                "Farmers Market API request failed or returned invalid JSON.",
            )

    @staticmethod
    def _unavailable(
        longitude: float,
        latitude: float,
        radius_miles: float,
        provenance: Provenance,
        message: str,
    ) -> FarmersMarketSearchResponse:
        return FarmersMarketSearchResponse(
            status=IntegrationStatus.UNAVAILABLE,
            longitude=longitude,
            latitude=latitude,
            radius_miles=radius_miles,
            provenance=provenance,
            error_message=message,
        )

    @staticmethod
    def _error(
        longitude: float,
        latitude: float,
        radius_miles: float,
        provenance: Provenance,
        message: str,
    ) -> FarmersMarketSearchResponse:
        return FarmersMarketSearchResponse(
            status=IntegrationStatus.ERROR,
            longitude=longitude,
            latitude=latitude,
            radius_miles=radius_miles,
            provenance=provenance,
            error_message=message,
        )
