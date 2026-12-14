"""Tests for the USDA Local Food Portal Farmers Market API client."""

import logging

import httpx
import pytest

from fpac_soil_mcp.clients import farmers_market
from fpac_soil_mcp.clients.farmers_market import FarmersMarketClient
from fpac_soil_mcp.core.config import settings
from fpac_soil_mcp.models.integration import IntegrationStatus


@pytest.mark.parametrize("status_code", [200, 400, 500])
@pytest.mark.parametrize("secret", ["SYNTHETIC_SECRET_DO_NOT_LOG", "SYNTHETIC+/=& SECRET"])
def test_farmers_market_client_redacts_httpx_info_logs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    status_code: int,
    secret: str,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    monkeypatch.setattr("fpac_soil_mcp.clients.http.sleep", lambda seconds: None)
    requested: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(status_code, json={"data": [{"listing_name": "Market"}]})

    client = FarmersMarketClient(
        api_key=secret,
        base_url="https://example.test/api/farmersmarket/",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    with caplog.at_level(logging.INFO):
        result = client.search_nearby(-93.62, 42.03, 30)

    expected_status = IntegrationStatus.SUCCESS if status_code == 200 else IntegrationStatus.ERROR
    assert result.status is expected_status
    assert len(requested) == (4 if status_code == 500 else 1)
    assert all(request.url.params["apikey"] == secret for request in requested)
    request_logs = [record.getMessage() for record in caplog.records if record.name == "httpx"]
    assert len(request_logs) == len(requested)
    assert all("https://example.test/api/farmersmarket/" in message for message in request_logs)
    assert all(f"{status_code}" in message for message in request_logs)
    encoded_secret = str(httpx.QueryParams({"apikey": secret})).split("=", 1)[1]
    for output in (caplog.text, result.model_dump_json()):
        assert secret not in output
        assert encoded_secret not in output


def test_httpx_logs_preserve_noncredential_request_urls(
    caplog: pytest.LogCaptureFixture,
) -> None:
    url = "https://example.test/public?radius=30"
    with (
        httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200))) as client,
        caplog.at_level(logging.INFO, logger="httpx"),
    ):
        client.get(url)

    assert url in caplog.text


def test_farmers_market_client_parses_directory_listings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    requested: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(
            200,
            json=[
                {
                    "listing_name": "Central Market",
                    "media_website": "https://example.test/market",
                    "location_state": "IA",
                    "location_city": "Ames",
                    "location_zipcode": "50010",
                    "season": "May-October",
                }
            ],
        )

    client = FarmersMarketClient(
        api_key="TEST_KEY",
        base_url="https://example.test/api/farmersmarket/",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = client.search_nearby(-93.62, 42.03, 30)

    assert result.status is IntegrationStatus.SUCCESS
    assert result.longitude == -93.62
    assert result.latitude == 42.03
    assert result.radius_miles == 30
    assert result.listings[0].listing_name == "Central Market"
    assert result.listings[0].location_city == "Ames"
    assert result.listings[0].model_extra == {"season": "May-October"}
    assert result.provenance.source_reference == "https://example.test/api/farmersmarket"
    assert requested[0].method == "GET"
    assert requested[0].url.params["apikey"] == "TEST_KEY"
    assert requested[0].headers["user-agent"] == "Mozilla/5.0 (compatible; FPAC-Soil-MCP/0.7.0)"
    assert requested[0].url.params["x"] == "-93.62"
    assert requested[0].url.params["y"] == "42.03"
    assert requested[0].url.params["radius"] == "30"
    assert "official FPPA or LESA" in result.limitations[-1]


def test_farmers_market_client_unwraps_portal_data_envelope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    client = FarmersMarketClient(
        api_key="TEST_KEY",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={"data": [{"listing_name": "Market", "location_city": "Ames"}]},
                )
            )
        ),
    )

    result = client.search_nearby(-93.62, 42.03, 30)

    assert result.status is IntegrationStatus.SUCCESS
    assert len(result.listings) == 1
    assert result.listings[0].listing_name == "Market"


def test_farmers_market_client_accepts_empty_directory_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    client = FarmersMarketClient(
        api_key="TEST_KEY",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[]))
        ),
    )

    result = client.search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.SUCCESS
    assert result.listings == []


def test_farmers_market_client_returns_unavailable_when_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", False)

    result = FarmersMarketClient(api_key="TEST_KEY").search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.UNAVAILABLE
    assert "disabled" in (result.error_message or "")


def test_farmers_market_client_returns_unavailable_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)

    result = FarmersMarketClient(api_key="").search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.UNAVAILABLE
    assert "not configured" in (result.error_message or "")


@pytest.mark.parametrize(
    ("longitude", "latitude", "radius"),
    [
        (-180.01, 0, 10),
        (180.01, 0, 10),
        (0, -90.01, 10),
        (0, 90.01, 10),
        (0, 0, 0),
        (0, 0, 100.01),
    ],
)
def test_farmers_market_client_rejects_invalid_search_parameters(
    longitude: float,
    latitude: float,
    radius: float,
) -> None:
    client = FarmersMarketClient(api_key="TEST_KEY")

    with pytest.raises(ValueError):
        client.search_nearby(longitude, latitude, radius)


def test_farmers_market_client_sanitizes_upstream_error_details(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    secret = "TEST_SECRET_DO_NOT_LOG"
    original_request = farmers_market.execute_http_request_with_retry

    def no_retry(method: str, url: str, **kwargs: object) -> httpx.Response:
        return original_request(method, url, max_retries=0, **kwargs)

    monkeypatch.setattr(farmers_market, "execute_http_request_with_retry", no_retry)
    client = FarmersMarketClient(
        api_key=secret,
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(500))
        ),
    )

    result = client.search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.ERROR
    assert "HTTP 500" in (result.error_message or "")
    assert secret not in (result.error_message or "")
    assert secret not in caplog.text
    assert secret not in result.provenance.source_reference


def test_farmers_market_client_sanitizes_request_exception(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    secret = "TEST_SECRET_DO_NOT_LOG"
    original_request = farmers_market.execute_http_request_with_retry

    def no_retry(method: str, url: str, **kwargs: object) -> httpx.Response:
        return original_request(method, url, max_retries=0, **kwargs)

    monkeypatch.setattr(farmers_market, "execute_http_request_with_retry", no_retry)

    def fail_request(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    client = FarmersMarketClient(
        api_key=secret,
        http_client=httpx.Client(transport=httpx.MockTransport(fail_request)),
    )

    result = client.search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.ERROR
    assert secret not in (result.error_message or "")
    assert secret not in caplog.text


@pytest.mark.parametrize(
    "payload",
    [
        {"error": "bad key"},
        ["not a listing"],
        {"data": [{"error": "authorization failed"}]},
        {"data": [{"listing_name": "  "}]},
    ],
)
def test_farmers_market_client_rejects_malformed_listing_payload(
    monkeypatch: pytest.MonkeyPatch,
    payload: object,
) -> None:
    monkeypatch.setattr(settings, "usda_local_food_enabled", True)
    client = FarmersMarketClient(
        api_key="TEST_KEY",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
        ),
    )

    result = client.search_nearby(0, 0, 10)

    assert result.status is IntegrationStatus.ERROR
    assert result.listings == []
    assert result.error_message
