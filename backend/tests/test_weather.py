"""Meteoroloji servisi ve endpoint testleri.

Dış API çağrıları httpx.MockTransport ile taklit edilir; gerçek istek
gönderilmez.
"""

import asyncio
from typing import Any, Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.weather import get_weather_service
from app.services.open_meteo import (
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService


def _sample_payload() -> dict[str, Any]:
    return {
        "latitude": 41.2,
        "longitude": 32.6,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {
            "time": "iso8601",
            "interval": "seconds",
            "temperature_2m": "°C",
            "apparent_temperature": "°C",
            "relative_humidity_2m": "%",
            "wind_speed_10m": "km/h",
            "wind_direction_10m": "°",
            "precipitation": "mm",
        },
        "current": {
            "time": "2026-12-12T18:00",
            "interval": 900,
            "temperature_2m": -3.5,
            "apparent_temperature": -6.4,
            "relative_humidity_2m": 82,
            "wind_speed_10m": 6.2,
            "wind_direction_10m": 250,
            "precipitation": 0.0,
        },
    }


def _ok_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=_sample_payload())


def _make_service(handler: Callable[[httpx.Request], httpx.Response]):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, base_url="https://test.local")
    return OpenMeteoWeatherService(client, base_url="https://test.local/forecast")


def _override_dependency(handler: Callable[[httpx.Request], httpx.Response]):
    async def _generator():
        yield _make_service(handler)

    app.dependency_overrides[get_weather_service] = _generator


# ── Servis düzeyi testleri ─────────────────────────────────────────


def test_weather_service_success():
    service = _make_service(_ok_handler)
    data = asyncio.run(service.get_current())

    assert data.current.time == "2026-12-12T18:00+03:00"  # açık UTC offset'i
    assert data.current.temperature == -3.5
    assert data.current.apparent_temperature == -6.4  # hissedilen sıcaklık
    assert data.current.humidity == 82
    assert data.current.wind_speed == 6.2
    assert data.current.wind_direction == 250
    assert data.current.precipitation == 0.0
    # bu aşamada istenmeyen sözleşme alanları null
    assert data.current.pressure is None
    assert data.current.boundary_layer_height is None
    # birimler API yanıtından korunur
    assert data.units.temperature == "°C"
    assert data.units.apparent_temperature == "°C"
    assert data.units.wind_speed == "km/h"
    assert data.units.precipitation == "mm"
    # kaynak model verisi olarak işaretlenir
    assert data.provenance[0].origin == "model"
    assert data.location.name == "Karabük"


def test_weather_service_missing_values_become_none():
    payload = _sample_payload()
    payload["current"].pop("wind_speed_10m")  # alan hiç yok
    payload["current"].pop("apparent_temperature")  # alan hiç yok
    payload["current"]["precipitation"] = None  # API null döndürdü

    service = _make_service(lambda request: httpx.Response(200, json=payload))
    data = asyncio.run(service.get_current())

    assert data.current.wind_speed is None  # eksik alan 0 değil null
    assert data.current.apparent_temperature is None
    assert data.current.precipitation is None
    assert data.current.temperature == -3.5  # diğerleri korunur


def test_weather_service_negative_temperature_preserved():
    payload = _sample_payload()
    payload["current"]["temperature_2m"] = -12.7  # kış senaryosu

    service = _make_service(lambda request: httpx.Response(200, json=payload))
    data = asyncio.run(service.get_current())

    assert data.current.temperature == -12.7  # eksi sıcaklık düşürülmez


def test_weather_service_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    service = _make_service(handler)
    with pytest.raises(OpenMeteoTimeoutError):
        asyncio.run(service.get_current())


def test_weather_service_http_500():
    service = _make_service(lambda request: httpx.Response(500, text="boom"))
    with pytest.raises(OpenMeteoHTTPError) as exc_info:
        asyncio.run(service.get_current())
    assert exc_info.value.status_code == 500


# ── Endpoint testleri ──────────────────────────────────────────────


def test_weather_endpoint_success_contract_shape():
    _override_dependency(_ok_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/weather/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()

    # ApiResponse zarfı
    assert body["ok"] is True
    assert body["usedFallback"] is False
    assert body["error"] is None

    data = body["data"]
    assert data["contractVersion"] == "0.1.0"
    assert data["location"]["name"] == "Karabük"

    # WeatherPoint alan adları (sözleşme anahtarları)
    current = data["current"]
    assert set(current.keys()) == {
        "time", "temperature", "apparentTemperature", "windSpeed",
        "windDirection", "humidity", "pressure", "boundaryLayerHeight",
        "precipitation",
    }
    assert current["temperature"] == -3.5
    assert current["apparentTemperature"] == -6.4
    assert current["windSpeed"] == 6.2
    assert current["time"].endswith("+03:00")
    assert current["windDirection"] == 250
    assert current["pressure"] is None

    assert data["units"]["windSpeed"] == "km/h"
    assert data["provenance"][0]["origin"] == "model"


def test_weather_endpoint_timeout_returns_504():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/weather/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["error"]["messageTr"]


def test_weather_endpoint_http_error_returns_502():
    _override_dependency(lambda request: httpx.Response(500, text="boom"))
    try:
        with TestClient(app) as client:
            response = client.get("/api/weather/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"
