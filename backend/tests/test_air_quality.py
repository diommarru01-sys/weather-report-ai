"""Open-Meteo entegrasyonu testleri.

Dış API çağrıları httpx.MockTransport ile taklit edilir. Canlı test
yalnızca LIVE_API_TESTS=1 ortam değişkeniyle çalışır ve gerçek API'ye
tek istek gönderir.
"""

import asyncio
import os
from datetime import datetime, timedelta
from typing import Any, Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.air_quality import get_air_quality_service
from app.api.weather import get_weather_service
from app.main import app
from app.services.open_meteo import (
    OpenMeteoAirQualityService,
    OpenMeteoConnectionError,
    OpenMeteoDataError,
    OpenMeteoHTTPError,
    OpenMeteoTimeoutError,
)
from app.services.weather import OpenMeteoWeatherService

CURRENT_TIME = "2026-12-12T18:00"
HOURLY_COUNT = 30  # 2026-12-11T13:00 ... 2026-12-12T18:00


def _hours(n: int, end: str = CURRENT_TIME) -> list[str]:
    end_dt = datetime.fromisoformat(end)
    return [
        (end_dt - timedelta(hours=n - 1 - i)).strftime("%Y-%m-%dT%H:%M")
        for i in range(n)
    ]


def _sample_payload() -> dict[str, Any]:
    times = _hours(HOURLY_COUNT)
    payload: dict[str, Any] = {
        "latitude": 41.2,
        "longitude": 32.600002,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {
            "time": "iso8601",
            "pm2_5": "μg/m³",
            "pm10": "μg/m³",
            "nitrogen_dioxide": "μg/m³",
            "sulphur_dioxide": "μg/m³",
            "carbon_monoxide": "μg/m³",
            "ozone": "μg/m³",
            "european_aqi": "EAQI",
        },
        "current": {
            "time": CURRENT_TIME,
            "interval": 3600,
            "pm2_5": 38.4,
            "pm10": 44.9,
            "nitrogen_dioxide": 7.8,
            "sulphur_dioxide": 2.8,
            "carbon_monoxide": 377.0,
            "ozone": 42.0,
            "european_aqi": 53,
        },
        "hourly_units": {
            "time": "iso8601",
            "pm2_5": "μg/m³",
            "pm10": "μg/m³",
            "nitrogen_dioxide": "μg/m³",
            "sulphur_dioxide": "μg/m³",
            "carbon_monoxide": "μg/m³",
            "ozone": "μg/m³",
            "european_aqi": "EAQI",
        },
        "hourly": {
            "time": times,
            "pm2_5": [20.0 + i * 0.5 for i in range(HOURLY_COUNT)],
            "pm10": [30.0 + i * 0.5 for i in range(HOURLY_COUNT)],
            "nitrogen_dioxide": [5.0 + (i % 5) for i in range(HOURLY_COUNT)],
            "sulphur_dioxide": [2.0 + (i % 3) for i in range(HOURLY_COUNT)],
            "carbon_monoxide": [250.0 + i * 2 for i in range(HOURLY_COUNT)],
            "ozone": [30.0 + (i % 8) for i in range(HOURLY_COUNT)],
            "european_aqi": [40 + (i % 20) for i in range(HOURLY_COUNT)],
        },
    }
    # Pencere içinde (son 24 saat) bir eksik değer: index 10
    payload["hourly"]["pm2_5"][10] = None
    return payload


def _make_service(handler: Callable[[httpx.Request], httpx.Response]):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, base_url="https://test.local")
    return OpenMeteoAirQualityService(client, base_url="https://test.local/air-quality")


def _ok_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=_sample_payload())


def _weather_payload() -> dict[str, Any]:
    return {
        "latitude": 41.2,
        "longitude": 32.6,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {
            "time": "iso8601",
            "temperature_2m": "°C",
            "apparent_temperature": "°C",
            "relative_humidity_2m": "%",
            "wind_speed_10m": "km/h",
            "wind_direction_10m": "°",
            "precipitation": "mm",
        },
        "current": {
            "time": CURRENT_TIME,
            "interval": 900,
            "temperature_2m": -3.5,
            "apparent_temperature": -6.4,
            "relative_humidity_2m": 82,
            "wind_speed_10m": 6.2,
            "wind_direction_10m": 250,
            "precipitation": 0.0,
        },
    }


def _make_weather_service(handler: Callable[[httpx.Request], httpx.Response]):
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport, base_url="https://test.local")
    return OpenMeteoWeatherService(client, base_url="https://test.local/forecast")


def _override_dependency(
    handler: Callable[[httpx.Request], httpx.Response],
    weather_handler: Callable[[httpx.Request], httpx.Response] | None = None,
):
    """Hava kalitesi ve (isteğe bağlı) meteoroloji servislerini taklit eder.

    ``/api/air/current`` endpoint'i iki servise de bağımlı olduğundan,
    testlerde gerçek API çağrısı olmaması için meteoroloji servisi de
    override edilir.
    """
    if weather_handler is None:
        weather_handler = lambda request: httpx.Response(  # noqa: E731
            200, json=_weather_payload()
        )

    async def _air_generator():
        yield _make_service(handler)

    async def _weather_generator():
        yield _make_weather_service(weather_handler)

    app.dependency_overrides[get_air_quality_service] = _air_generator
    app.dependency_overrides[get_weather_service] = _weather_generator


# ── Servis düzeyi testleri ─────────────────────────────────────────


def test_service_success():
    service = _make_service(_ok_handler)
    data = asyncio.run(service.get_current())

    assert data.current.pm2_5 == 38.4
    assert data.current.eaqi == 53
    assert data.current.o3 == 42.0  # ozon artık isteniyor
    assert len(data.last_24h) == 24
    # zaman damgaları açık UTC offset'i taşır
    assert data.current.time == CURRENT_TIME + "+03:00"
    assert data.last_24h[-1].time == CURRENT_TIME + "+03:00"
    assert data.last_24h[0].time == _hours(24)[0] + "+03:00"
    # pencere içindeki eksik değer null taşınır (index 10 → pencerede 4. konum)
    assert data.last_24h[4].pm2_5 is None
    assert data.quality.expected_points == 168  # 24 saat * 7 alan (o3 dahil)
    assert data.quality.present_points == 167
    assert data.quality.completeness == pytest.approx(167 / 168, abs=1e-4)


def test_service_missing_values_become_null():
    payload = _sample_payload()
    payload["hourly"]["pm2_5"] = [None] * HOURLY_COUNT  # tümü eksik
    payload["current"].pop("pm10")  # current içinde alan hiç yok

    service = _make_service(lambda request: httpx.Response(200, json=payload))
    data = asyncio.run(service.get_current())

    assert data.current.pm10 is None  # eksik alan 0 değil null
    assert all(point.pm2_5 is None for point in data.last_24h)
    assert "pm2_5" in data.quality.missing
    assert data.quality.present_points == 24 * 6  # o3 dahil 7 alandan 6'sı dolu
    assert data.quality.completeness == pytest.approx(144 / 168, abs=1e-4)


def test_service_negative_values_dropped():
    payload = _sample_payload()
    payload["hourly"]["pm10"][12] = -5.0  # fiziksel olarak imkânsız

    service = _make_service(lambda request: httpx.Response(200, json=payload))
    data = asyncio.run(service.get_current())

    dropped_index_in_window = 12 - (HOURLY_COUNT - 24)
    assert data.last_24h[dropped_index_in_window].pm10 is None
    assert data.quality.invalid_values_dropped == 1


def test_service_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    service = _make_service(handler)
    with pytest.raises(OpenMeteoTimeoutError):
        asyncio.run(service.get_current())


def test_service_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("bağlantı kurulamadı")

    service = _make_service(handler)
    with pytest.raises(OpenMeteoConnectionError):
        asyncio.run(service.get_current())


def test_service_http_500():
    service = _make_service(lambda request: httpx.Response(500, text="boom"))
    with pytest.raises(OpenMeteoHTTPError) as exc_info:
        asyncio.run(service.get_current())
    assert exc_info.value.status_code == 500


def test_service_invalid_json():
    service = _make_service(
        lambda request: httpx.Response(200, text="<html>not json</html>")
    )
    with pytest.raises(OpenMeteoDataError):
        asyncio.run(service.get_current())


# ── Endpoint / sözleşme testleri ───────────────────────────────────


def test_endpoint_contract_shape():
    _override_dependency(_ok_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()

    # ApiResponse zarfı
    assert body["ok"] is True
    assert body["usedFallback"] is False
    assert body["error"] is None
    assert body["data"] is not None

    data = body["data"]
    # AirQualitySnapshot (kısmi) alan adları — contracts.ts anahtarları
    assert data["contractVersion"] == "0.1.0"
    assert data["aqiStandard"] == "EU_AQI"
    assert data["location"]["name"] == "Karabük"
    assert data["location"]["coordinates"]["lat"] == 41.2
    assert data["location"]["coordinates"]["elevationM"] == 302.0

    # AirPoint alanları
    assert set(data["current"].keys()) == {
        "time", "pm2_5", "pm10", "no2", "so2", "co", "o3", "eaqi",
    }
    assert data["current"]["no2"] == 7.8  # nitrogen_dioxide eşlemesi
    assert data["current"]["so2"] == 2.8  # sulphur_dioxide eşlemesi
    assert data["current"]["co"] == 377.0  # carbon_monoxide eşlemesi
    assert data["current"]["o3"] == 42.0  # ozon artık isteniyor
    assert data["current"]["time"].endswith("+03:00")

    assert isinstance(data["last24h"], list) and len(data["last24h"]) == 24

    # Meteoroloji alanları /api/weather/current servisinde beslenir
    assert isinstance(data["weather"], list) and len(data["weather"]) == 1
    weather_point = data["weather"][0]
    assert set(weather_point.keys()) == {
        "time", "temperature", "apparentTemperature", "windSpeed",
        "windDirection", "humidity", "pressure", "boundaryLayerHeight",
        "precipitation",
    }
    assert weather_point["temperature"] == -3.5
    assert weather_point["apparentTemperature"] == -6.4
    assert weather_point["windSpeed"] == 6.2
    assert weather_point["time"].endswith("+03:00")

    # Birimler API yanıtından korunur
    assert data["units"]["pm2_5"] == "μg/m³"
    assert data["units"]["no2"] == "μg/m³"
    assert data["units"]["o3"] == "μg/m³"
    assert data["units"]["windSpeed"] == "km/h"

    # DataQuality
    assert data["quality"]["expectedPoints"] == 168
    assert "invalidValuesDropped" in data["quality"]
    assert "warnings" in data["quality"]

    # Sözleşme alanları: currentCategory canonical EAQI tablosundan
    assert data["currentCategory"] == "moderate"  # EAQI 53 → 40-60 bandı

    # stations: yalnızca model_grid kaydı; gerçek istasyon uydurulmaz
    assert isinstance(data["stations"], list) and len(data["stations"]) == 1
    station = data["stations"][0]
    assert station["kind"] == "model_grid"
    assert station["id"] == "karabuk-model-grid"
    assert station["coordinates"]["lat"] == 41.2
    assert "pm2_5" in station["pollutants"]
    assert station["latest"] is None  # model_grid için okuma yok (sözleşme)
    assert station["provenance"]["origin"] == "model"

    # Provenance: kaynak model verisi olarak işaretlenir
    provenance = data["provenance"][0]
    assert provenance["origin"] == "model"
    assert "Open-Meteo" in provenance["source"]
    assert provenance["fetchedAt"]
    assert provenance["spatialResolutionKm"] == 11.0
    assert provenance["note"]


def test_both_paths_return_same_format():
    _override_dependency(_ok_handler)
    try:
        with TestClient(app) as client:
            contract_path = client.get("/api/air/current")
            compat_path = client.get("/api/air-quality/current")
    finally:
        app.dependency_overrides.clear()

    assert contract_path.status_code == 200
    assert compat_path.status_code == 200
    assert contract_path.json()["data"] == compat_path.json()["data"]


def test_endpoint_timeout_returns_504():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["error"]["messageTr"]


def test_endpoint_http_error_returns_502():
    _override_dependency(lambda request: httpx.Response(500, text="boom"))
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_endpoint_invalid_data_returns_502():
    _override_dependency(
        lambda request: httpx.Response(200, text="<html>not json</html>")
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/air-quality/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "INVALID_DATA"


# ── Geçmiş veri endpoint testleri ──────────────────────────────────

HISTORY_DAYS = 2  # 2025-12-01 ... 2025-12-02 (48 saat)


def _history_payload() -> dict[str, Any]:
    times = [f"2025-12-01T{h:02d}:00" for h in range(24)] + [
        f"2025-12-02T{h:02d}:00" for h in range(24)
    ]
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.600002,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "hourly_units": {
            "time": "iso8601",
            "pm2_5": "μg/m³",
            "pm10": "μg/m³",
            "nitrogen_dioxide": "μg/m³",
            "sulphur_dioxide": "μg/m³",
            "carbon_monoxide": "μg/m³",
            "ozone": "μg/m³",
            "european_aqi": "EAQI",
        },
        "hourly": {
            "time": times,
            "pm2_5": [15.0 + (i % 10) for i in range(n)],
            "pm10": [25.0 + (i % 12) for i in range(n)],
            "nitrogen_dioxide": [4.0 + (i % 5) for i in range(n)],
            "sulphur_dioxide": [2.0 + (i % 3) for i in range(n)],
            "carbon_monoxide": [240.0 + i for i in range(n)],
            "ozone": [28.0 + (i % 6) for i in range(n)],
            "european_aqi": [35 + (i % 15) for i in range(n)],
        },
    }


def test_history_endpoint_success():
    _override_dependency(lambda request: httpx.Response(200, json=_history_payload()))
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/air/history",
                params={"start_date": "2025-12-01", "end_date": "2025-12-02"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["error"] is None
    data = body["data"]
    assert data["startDate"] == "2025-12-01"
    assert data["endDate"] == "2025-12-02"
    assert data["contractVersion"] == "0.1.0"
    assert data["provenance"][0]["origin"] == "model"
    assert data["units"]["pm2_5"] == "μg/m³"
    assert len(data["hourly"]) == HISTORY_DAYS * 24
    # kronolojik sıra; zaman damgaları açık UTC offset'i taşır
    times = [point["time"] for point in data["hourly"]]
    assert times == sorted(times)
    assert data["hourly"][0]["time"].endswith("+03:00")
    assert data["hourly"][0]["pm2_5"] == 15.0
    assert data["hourly"][0]["o3"] == 28.0
    assert data["quality"]["expectedPoints"] == HISTORY_DAYS * 24 * 7


def test_history_endpoint_invalid_date_format_returns_400():
    _override_dependency(lambda request: httpx.Response(200, json=_history_payload()))
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/air/history",
                params={"start_date": "2025-13-01", "end_date": "2025-12-02"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 400
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "INVALID_DATA"
    assert "tarih" in body["error"]["messageTr"]


def test_history_endpoint_future_end_date_returns_400():
    _override_dependency(lambda request: httpx.Response(200, json=_history_payload()))
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/air/history",
                params={"start_date": "2025-12-01", "end_date": "2030-01-01"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DATA"


def test_history_endpoint_start_after_end_returns_400():
    _override_dependency(lambda request: httpx.Response(200, json=_history_payload()))
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/air/history",
                params={"start_date": "2025-12-02", "end_date": "2025-12-01"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DATA"


def test_endpoint_weather_failure_leaves_weather_empty():
    """Meteoroloji servisi başarısızsa hava kalitesi yanıtı yine de döner."""

    def weather_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("meteoroloji zaman aşımı")

    _override_dependency(_ok_handler, weather_handler=weather_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["current"]["pm2_5"] == 38.4
    assert body["data"]["weather"] == []  # meteoroloji yok, sahte veri yok


def test_history_endpoint_timeout_returns_504():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(handler)
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/air/history",
                params={"start_date": "2025-12-01", "end_date": "2025-12-02"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    assert response.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


# ── Tahmin endpoint testleri ───────────────────────────────────────

FORECAST_HOURS = 48


def _forecast_payload() -> dict[str, Any]:
    start = datetime.fromisoformat(CURRENT_TIME)
    times = [
        (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M")
        for i in range(FORECAST_HOURS)
    ]
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.600002,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "hourly_units": {
            "time": "iso8601",
            "pm2_5": "μg/m³",
            "pm10": "μg/m³",
            "nitrogen_dioxide": "μg/m³",
            "sulphur_dioxide": "μg/m³",
            "carbon_monoxide": "μg/m³",
            "ozone": "μg/m³",
            "european_aqi": "EAQI",
        },
        "hourly": {
            "time": times,
            "pm2_5": [18.0 + (i % 9) for i in range(n)],
            "pm10": [28.0 + (i % 11) for i in range(n)],
            "nitrogen_dioxide": [5.0 + (i % 4) for i in range(n)],
            "sulphur_dioxide": [2.0 + (i % 3) for i in range(n)],
            "carbon_monoxide": [260.0 + i for i in range(n)],
            "ozone": [30.0 + (i % 7) for i in range(n)],
            "european_aqi": [38 + (i % 18) for i in range(n)],
        },
    }


def test_forecast_endpoint_success_and_contract():
    _override_dependency(
        lambda request: httpx.Response(200, json=_forecast_payload())
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/forecast")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()

    # ApiResponse zarfı
    assert body["ok"] is True
    assert body["usedFallback"] is False
    assert body["error"] is None

    data = body["data"]
    # AirQualityForecast alan adları (sözleşme anahtarları)
    assert set(data.keys()) == {
        "contractVersion", "location", "aqiStandard", "units",
        "hourly", "plainSummaryTr", "quality", "provenance",
    }
    assert data["contractVersion"] == "0.1.0"
    assert data["aqiStandard"] == "EU_AQI"
    assert data["location"]["name"] == "Karabük"
    assert data["units"]["pm2_5"] == "μg/m³"

    # 48 saatlik seri, mevcut saatten başlar, kronolojik, offset'li
    hourly = data["hourly"]
    assert len(hourly) == FORECAST_HOURS
    assert hourly[0]["time"] == CURRENT_TIME + "+03:00"
    times = [point["time"] for point in hourly]
    assert times == sorted(times)

    # ForecastPoint = AirPoint + category + weather
    assert set(hourly[0].keys()) == {
        "time", "pm2_5", "pm10", "no2", "so2", "co", "o3", "eaqi",
        "category", "weather",
    }
    # category canonical EAQI sınıflandırmasıyla doldurulur (EAQI 38 → fair)
    assert hourly[0]["category"] == "fair"
    assert hourly[0]["pm2_5"] == 18.0
    assert hourly[0]["o3"] == 30.0

    # Varsayılan meteoroloji mock'u saatlik veri içermediğinden weather
    # null'dır; hava kalitesi tahmini yine döner ve uyarı eklenir.
    assert hourly[0]["weather"] is None
    assert any("meteoroloji" in w.lower() for w in data["quality"]["warnings"])

    # Özet yalnızca veriden gelen sayıları içerir
    assert "EAQI" in data["plainSummaryTr"]

    # Tahmin kaynağı model olarak işaretlenir
    assert data["provenance"][0]["origin"] == "model"
    assert data["quality"]["expectedPoints"] == FORECAST_HOURS * 7


def _weather_forecast_payload() -> dict[str, Any]:
    """Saatlik meteoroloji tahmini mock'u — tahmin saatleriyle birebir örtüşür."""
    start = datetime.fromisoformat(CURRENT_TIME)
    times = [
        (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M")
        for i in range(FORECAST_HOURS)
    ]
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.6,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "hourly_units": {"time": "iso8601"},
        "hourly": {
            "time": times,
            "temperature_2m": [5.0 + (i % 4) for i in range(n)],
            "apparent_temperature": [2.0 + (i % 3) for i in range(n)],
            "relative_humidity_2m": [80.0] * n,
            "wind_speed_10m": [6.0 + (i % 5) for i in range(n)],
            "wind_direction_10m": [250.0] * n,
            "precipitation": [0.0] * n,
        },
    }


def test_forecast_endpoint_matches_hourly_weather():
    _override_dependency(
        lambda request: httpx.Response(200, json=_forecast_payload()),
        weather_handler=lambda request: httpx.Response(
            200, json=_weather_forecast_payload()
        ),
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/forecast")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True

    hourly = body["data"]["hourly"]
    assert len(hourly) == FORECAST_HOURS
    # Her saat için meteoroloji zaman damgasıyla eşleşti
    matched = [point["weather"] for point in hourly if point["weather"]]
    assert len(matched) == FORECAST_HOURS
    assert matched[0]["time"] == CURRENT_TIME + "+03:00"
    assert matched[0]["temperature"] == 5.0
    assert matched[0]["windSpeed"] == 6.0
    # Kategori her eaqi değeri için dolu (eaqi hep mevcut)
    assert all(point["category"] is not None for point in hourly)
    # Meteoroloji alındığı için eksik uyarısı yok
    assert not any(
        "meteoroloji" in w.lower() for w in body["data"]["quality"]["warnings"]
    )


def test_forecast_endpoint_timeout_returns_504():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/forecast")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_forecast_endpoint_http_error_returns_502():
    _override_dependency(lambda request: httpx.Response(500, text="boom"))
    try:
        with TestClient(app) as client:
            response = client.get("/api/air/forecast")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


# ── Canlı API testi (yalnızca LIVE_API_TESTS=1 ile) ────────────────

@pytest.mark.skipif(
    not os.getenv("LIVE_API_TESTS"),
    reason="Gerçek Open-Meteo çağrısı; LIVE_API_TESTS=1 ile etkinleşir",
)
def test_live_open_meteo_current():
    async def run() -> Any:
        async with httpx.AsyncClient(timeout=15.0) as client:
            return await OpenMeteoAirQualityService(client).get_current()

    data = asyncio.run(run())

    # Değerler sabit varsayılmaz; yalnızca tür/aralık denetlenir.
    assert data.provenance[0].origin == "model"
    assert data.current.time
    for field in ("pm2_5", "pm10", "no2", "so2", "co", "o3", "eaqi"):
        value = getattr(data.current, field)
        assert value is None or value >= 0
    assert 1 <= len(data.last_24h) <= 24
    assert data.units.pm2_5 == "μg/m³"
    assert data.location.coordinates.lat == pytest.approx(41.2, abs=0.5)
