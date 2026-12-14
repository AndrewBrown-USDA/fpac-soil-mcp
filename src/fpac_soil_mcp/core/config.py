"""Configuration settings for fpac-soil-mcp."""

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings for FPAC Soil MCP server."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # SDA API Configuration
    sda_tabular_url: str = Field(
        default="https://sdmdataaccess.nrcs.usda.gov/Tabular/post.rest",
        description="USDA NRCS Soil Data Access Tabular Query endpoint",
    )
    request_timeout_seconds: float = Field(
        default=30.0,
        description="HTTP request timeout in seconds for SDA queries",
    )
    max_retries: int = Field(
        default=3,
        description="Maximum retry attempts for transient SDA HTTP/connection errors",
    )

    # USDA NASS Quick Stats Configuration
    nass_api_key: str | None = Field(
        default=None,
        description="Optional API key for USDA NASS Quick Stats API",
    )
    nass_base_url: str = Field(
        default="https://quickstats.nass.usda.gov/api/api_GET/",
        description="Base URL for USDA NASS Quick Stats API",
    )
    nass_enabled: bool = Field(
        default=False,
        description="Whether USDA NASS integration is actively enabled",
    )
    nass_census_year: int = Field(
        default=2022,
        description="Default baseline Census of Agriculture year",
    )

    # USDA Local Food Portal Farmers Market API Configuration
    usda_local_food_api_key: str | None = Field(
        default=None,
        description="Optional API key for the USDA Local Food Portal API",
    )
    usda_local_food_base_url: str = Field(
        default="https://www.usdalocalfoodportal.com/api/farmersmarket/",
        description="USDA Local Food Portal Farmers Market API endpoint",
    )
    usda_local_food_enabled: bool = Field(
        default=False,
        description="Whether USDA Local Food Portal integration is actively enabled",
    )

    # USDA NASS Cropland Data Layer ImageServer Configuration
    nass_cdl_image_server_url: str = Field(
        default="https://pdi.scinet.usda.gov/image/rest/services/CDL_WM/ImageServer",
        description="USDA NASS Cropland Data Layer ArcGIS ImageServer endpoint",
    )
    nass_cdl_metadata_cache_seconds: float = Field(
        default=900.0,
        description="Duration in seconds to cache validated CDL ImageServer metadata",
    )

    # Census TIGERweb Configuration
    tigerweb_rest_url: str = Field(
        default="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Urban/MapServer/0",
        description="Census TIGERweb 2020 Urban Areas Layer endpoint",
    )
    tigerweb_urban_layer_id: int = Field(
        default=0,
        description="Layer index for 2020 Census Urban Areas",
    )
    tigerweb_timeout_seconds: float = Field(
        default=15.0,
        description="HTTP request timeout for TIGERweb spatial queries",
    )

    # SDA Interpretation Rules & NCCPI Allowlist
    sda_interpretation_rules_allowed: list[str] = Field(
        default_factory=lambda: [
            "NCCPI - National Commodity Crop Productivity Index (Ver 3.0)",
            "NCCPI - Corn and Soybeans Crop Productivity Index",
            "NCCPI - Small Grains Crop Productivity Index",
            "NCCPI - Cotton Crop Productivity Index",
            "Farmland Classification",
        ],
        description="Allowlist of supported SDA interpretation rule names",
    )
    sda_aggregation_methods_allowed: list[str] = Field(
        default_factory=lambda: [
            "Weighted Average",
            "Dominant Component",
        ],
        description="Allowlist of supported component aggregation methods",
    )

    # Map Result Configuration (ADR 0017)
    map_simplify_tolerance_m: float = Field(
        default=1.0,
        description="Display-only simplification tolerance in metres (EPSG:6933); 0 disables",
    )
    map_max_geojson_bytes: int = Field(
        default=2_000_000,
        description="Maximum serialized GeoJSON bytes across map layers per response",
    )

    # MCP Server Configuration
    mcp_transport: str = Field(
        default="stdio",
        description="Transport type for FastMCP (stdio, sse, or http)",
    )
    mcp_host: str = Field(
        default="0.0.0.0",
        description="Host to bind when using SSE or HTTP transport",
    )
    mcp_port: int = Field(
        default=8000,
        description="Port to bind when using SSE or HTTP transport",
        validation_alias=AliasChoices("mcp_port", "DATABRICKS_APP_PORT"),
    )

    @field_validator(
        "sda_tabular_url",
        "nass_base_url",
        "nass_cdl_image_server_url",
        "usda_local_food_base_url",
        "tigerweb_rest_url",
    )
    @classmethod
    def _validate_urls(cls, v: str, info) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError(f"{info.field_name} must be a valid HTTP/HTTPS URL.")
        return v

    @field_validator(
        "request_timeout_seconds", "tigerweb_timeout_seconds", "nass_cdl_metadata_cache_seconds"
    )
    @classmethod
    def _validate_timeouts(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Timeout must be a positive number of seconds.")
        return v

    @field_validator("max_retries")
    @classmethod
    def _validate_retries(cls, v: int) -> int:
        if v < 0:
            raise ValueError("max_retries cannot be negative.")
        return v

    @field_validator("map_simplify_tolerance_m")
    @classmethod
    def _validate_map_tolerance(cls, v: float) -> float:
        if v < 0:
            raise ValueError("map_simplify_tolerance_m cannot be negative.")
        return v

    @field_validator("map_max_geojson_bytes")
    @classmethod
    def _validate_map_max_bytes(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("map_max_geojson_bytes must be a positive number of bytes.")
        return v

    @field_validator("nass_census_year")
    @classmethod
    def _validate_year(cls, v: int) -> int:
        if v < 1900 or v > 2100:
            raise ValueError(f"nass_census_year '{v}' is outside valid range [1900, 2100].")
        return v

    @model_validator(mode="after")
    def _validate_capabilities(self) -> "Settings":
        if self.nass_enabled and not (self.nass_api_key and self.nass_api_key.strip()):
            raise ValueError("nass_api_key is required when nass_enabled is set to True.")
        if self.usda_local_food_enabled and not (
            self.usda_local_food_api_key and self.usda_local_food_api_key.strip()
        ):
            raise ValueError(
                "usda_local_food_api_key is required when usda_local_food_enabled is set to True."
            )
        return self

    def validate_nass_capability(self) -> None:
        """Explicit capability check for callers attempting to execute NASS queries."""
        if not (self.nass_api_key and self.nass_api_key.strip()):
            raise ValueError("USDA NASS integration requires 'nass_api_key' to be configured.")


settings = Settings()
