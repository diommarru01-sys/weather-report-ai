"""Yaşam tarzı, bölge karşılaştırma ve simülasyon testleri.

Dış API çağrıları httpx.MockTransport ile taklit edilir; gerçek istek
gönderilmez.
"""

from datetime import datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.regions import get_region_service
from app.main import app
from app.services.regions import RegionComparisonService
from tests.test_air_quality import (
    CURRENT_TIME,
    _forecast_payload,
    _hours,
    _override_dependency,
    _sample_payload,
    _weather_payload,
)

VALID_RATINGS = {"suitable", "caution", "unsuitable", "insufficient_data"}


def _forecast_times(count: int = 48) -> list[str]:
    start = datetime.fromisoformat(CURRENT_TIME)
    return [
        (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M")
        for i in range(count)
    ]


def _weather_forecast_payload(precipitation: float = 0.0) -> dict[str, Any]:
    times = _forecast_times()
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
            "temperature_2m": [5.0] * n,
            "apparent_temperature": [2.0] * n,
            "relative_humidity_2m": [80.0] * n,
            "wind_speed_10m": [6.0] * n,
            "wind_direction_10m": [250.0] * n,
            "precipitation": [precipitation] * n,
        },
    }


# ── GET /api/lifestyle/current ─────────────────────────────────────


def test_lifestyle_current_auto_data_and_clothing():
    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=_weather_payload()),
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/lifestyle/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["usedFallback"] is False

    data = body["data"]
    assert set(data.keys()) == {
        "contractVersion", "generatedAt", "location", "weather", "airQuality",
        "eaqiCategoryId", "eaqiCategoryLabelTr", "clothingTr",
        "outdoorWarningTr", "notesTr", "provenance",
    }
    # Veriler mevcut API'lerden otomatik alındı
    assert data["weather"]["temperature"] == -3.5
    assert data["airQuality"]["eaqi"] == 53
    assert data["eaqiCategoryId"] == "moderate"  # EAQI 53 → canonical bant
    # Etiket contracts.ts EAQI_CATEGORIES tablosuyla birebir
    assert data["eaqiCategoryLabelTr"] == "Orta"
    # Hissedilen -6.4 °C → kalın mont önerisi
    assert any("Kalın mont" in item for item in data["clothingTr"])
    # Kirlilik uyarısı ayrı ve kategoriye uygun
    assert "hassas" in data["outdoorWarningTr"].lower()
    assert {p["origin"] for p in data["provenance"]} == {"model"}


def test_lifestyle_current_missing_weather_no_clothing():
    payload = _weather_payload()
    payload["current"]["temperature_2m"] = None
    payload["current"]["apparent_temperature"] = None
    payload["current"]["precipitation"] = None

    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=payload),
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/lifestyle/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["clothingTr"] == []  # eksik veriyle öneri uydurulmaz
    assert any("eksik" in note for note in data["notesTr"])


def test_lifestyle_current_timeout_returns_504():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(timeout_handler, weather_handler=timeout_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/lifestyle/current")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"


# ── GET /api/lifestyle/outdoor-hours ───────────────────────────────


def test_outdoor_hours_ratings_and_reasons():
    _override_dependency(
        lambda request: httpx.Response(200, json=_forecast_payload()),
        weather_handler=lambda request: httpx.Response(
            200, json=_weather_forecast_payload()
        ),
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/lifestyle/outdoor-hours")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True

    data = body["data"]
    assert set(data.keys()) == {
        "contractVersion", "generatedAt", "activity", "hours",
        "suitableHours", "unsuitableHours", "hasSuitableHour",
        "noneSuitableNoteTr", "provenance",
    }
    assert data["activity"] == "default"
    hours = data["hours"]
    assert len(hours) == 48
    assert hours[0]["time"] == CURRENT_TIME + "+03:00"
    for hour in hours:
        assert hour["rating"] in VALID_RATINGS
        assert hour["ratingTr"]
        assert hour["reasonsTr"], "her saat gerekçeli olmalı"
        assert hour["weather"]["windSpeed"] == 6.0
    # EAQI 38-39 (fair) saatleri varsayılan aktivite için uygun
    assert data["hasSuitableHour"] is True
    assert data["suitableHours"]
    assert data["noneSuitableNoteTr"] is None
    assert {p["origin"] for p in data["provenance"]} == {"model"}


def test_outdoor_hours_activity_changes_results():
    _override_dependency(
        lambda request: httpx.Response(200, json=_forecast_payload()),
        weather_handler=lambda request: httpx.Response(
            200, json=_weather_forecast_payload()
        ),
    )
    try:
        with TestClient(app) as client:
            walking = client.get("/api/lifestyle/outdoor-hours", params={"activity": "walking"})
            running = client.get("/api/lifestyle/outdoor-hours", params={"activity": "running"})
    finally:
        app.dependency_overrides.clear()

    assert walking.status_code == running.status_code == 200
    walking_data = walking.json()["data"]
    running_data = running.json()["data"]
    # Koşu daha katı: fair bant bile 'dikkatli' → uygun saat kalmaz
    assert walking_data["hasSuitableHour"] is True
    assert running_data["hasSuitableHour"] is False
    assert running_data["suitableHours"] == []
    assert running_data["noneSuitableNoteTr"] is not None
    # Alt küme ilişkisi: koşuya uygun saatler yürüyüşe de uygundur
    assert set(running_data["suitableHours"]) <= set(walking_data["suitableHours"])


def test_outdoor_hours_no_suitable_hours_due_to_rain():
    _override_dependency(
        lambda request: httpx.Response(200, json=_forecast_payload()),
        weather_handler=lambda request: httpx.Response(
            200, json=_weather_forecast_payload(precipitation=2.5)
        ),
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/lifestyle/outdoor-hours")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["hasSuitableHour"] is False
    assert data["noneSuitableNoteTr"] is not None
    assert all(hour["rating"] == "unsuitable" for hour in data["hours"])
    assert any("Yağış" in r for hour in data["hours"] for r in hour["reasonsTr"])


def test_outdoor_hours_invalid_activity_rejected():
    with TestClient(app) as client:
        response = client.get("/api/lifestyle/outdoor-hours", params={"activity": "swimming"})
    assert response.status_code == 422  # geçersiz aktivite reddedilir


# ── POST /api/simulation ───────────────────────────────────────────


def test_simulation_reacts_to_changes():
    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=_weather_payload()),
    )
    try:
        with TestClient(app) as client:
            base = client.post("/api/simulation", json={})
            warm = client.post("/api/simulation", json={"temperature": 22.0})
            rain = client.post(
                "/api/simulation",
                json={"temperature": 22.0, "precipitation": 5.0},
            )
    finally:
        app.dependency_overrides.clear()

    assert base.status_code == warm.status_code == rain.status_code == 200

    base_data = base.json()["data"]
    # Başlangıç değerleri otomatik alındı (elle PM/AQI girilmedi)
    assert base_data["baseDataTime"] == CURRENT_TIME + "+03:00"
    assert base_data["effectiveWeather"]["temperature"] == -3.5
    assert base_data["effectiveWeather"]["apparentTemperature"] == -6.4
    assert any("Kalın mont" in item for item in base_data["clothingTr"])
    assert base_data["outdoorRating"] == "caution"  # EAQI 53 (moderate)
    # Kirlilik senaryosu desteklenmiyor → null + açıklama
    assert base_data["pollutionScenario"] is None
    assert "desteklememektedir" in base_data["pollutionScenarioNoteTr"]
    assert base_data["provenance"][0]["origin"] == "simulation"

    warm_data = warm.json()["data"]
    assert warm_data["effectiveWeather"]["temperature"] == 22.0
    assert warm_data["effectiveWeather"]["apparentTemperature"] is None
    assert any("mont" not in item.lower() or "ince" in item.lower()
               for item in warm_data["clothingTr"])
    assert warm_data["clothingTr"] != base_data["clothingTr"]

    rain_data = rain.json()["data"]
    assert any("Şemsiye" in item for item in rain_data["clothingTr"])
    assert rain_data["outdoorRating"] == "unsuitable"  # yağış düşürdü
    assert any("Yağış" in r for r in rain_data["outdoorReasonsTr"])


def test_simulation_rejects_manual_pollution_input():
    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=_weather_payload()),
    )
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/simulation", json={"pm25": 999, "eaqi": 5}
            )
            invalid = client.post("/api/simulation", json={"temperature": 999.0})
    finally:
        app.dependency_overrides.clear()

    # Bilinmeyen alanlar (elle PM/AQI girişi dahil) sessizce yok sayılmaz
    assert response.status_code == 422
    assert invalid.status_code == 422  # aralık dışı sıcaklık reddedilir


def test_simulation_accepts_camelcase_and_snake_case():
    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=_weather_payload()),
    )
    try:
        with TestClient(app) as client:
            camel = client.post(
                "/api/simulation",
                json={
                    "windSpeed": 30.0,
                    "trafficFactor": 3.0,
                    "industryFactor": 2.0,
                },
            )
            snake = client.post(
                "/api/simulation",
                json={
                    "wind_speed": 30.0,
                    "traffic_factor": 3.0,
                    "industry_factor": 2.0,
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert camel.status_code == snake.status_code == 200
    for response in (camel, snake):
        data = response.json()["data"]
        # Değerler gerçekten simülasyon mantığına aktarıldı
        assert data["effectiveWeather"]["windSpeed"] == 30.0
        assert "trafik katsayısı 3" in data["pollutionScenarioNoteTr"]
        assert "sanayi katsayısı 2" in data["pollutionScenarioNoteTr"]
        assert data["provenance"][0]["origin"] == "simulation"


# ── POST /api/simulation: ilçe seçimi ──────────────────────────────


def test_simulation_with_district_id_uses_district_weather():
    """districtId verilirse seçili ilçenin canlı meteorolojisi kullanılır."""
    def weather_handler(request: httpx.Request) -> httpx.Response:
        latitude = str(request.url.params.get("latitude", ""))
        if latitude.startswith("41.25"):  # Safranbolu ilçe merkezi
            payload = _weather_payload()
            payload["current"]["temperature_2m"] = 11.0
            return httpx.Response(200, json=payload)
        return httpx.Response(200, json=_weather_payload())

    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=weather_handler,
    )
    try:
        with TestClient(app) as client:
            merkez = client.post("/api/simulation", json={})
            safranbolu = client.post(
                "/api/simulation", json={"districtId": "safranbolu"}
            )
    finally:
        app.dependency_overrides.clear()

    assert merkez.status_code == safranbolu.status_code == 200
    # districtId yoksa mevcut Karabük Merkez davranışı (geriye dönük uyum)
    assert merkez.json()["data"]["effectiveWeather"]["temperature"] == -3.5
    # İlçe seçilince o ilçenin canlı değeri başlangıç verisi olur
    assert safranbolu.json()["data"]["effectiveWeather"]["temperature"] == 11.0


def test_simulation_unknown_district_id_422():
    _override_dependency(
        lambda request: httpx.Response(200, json=_sample_payload()),
        weather_handler=lambda request: httpx.Response(200, json=_weather_payload()),
    )
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/simulation", json={"districtId": "ankara"}
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


# ── EAQI kategori tutarlılığı ──────────────────────────────────────


def test_eaqi_labels_and_bounds_match_canonical_contract():
    """Kanonik EAQI kategori ID'leri, Türkçe etiketleri ve eşikleri sabittir.

    contracts.ts EAQI_CATEGORIES tablosuyla birebir: good=İyi, fair=Makul,
    moderate=Orta, poor=Kötü, very_poor=Çok kötü, extremely_poor=Aşırı kötü.
    """
    from app.services.lifestyle import EAQI_CATEGORIES

    canonical = {
        "good": "İyi",
        "fair": "Makul",
        "moderate": "Orta",
        "poor": "Kötü",
        "very_poor": "Çok kötü",
        "extremely_poor": "Aşırı kötü",
    }
    labels = {category_id: label for category_id, label, _lo, _hi in EAQI_CATEGORIES}
    assert labels == canonical
    # Sayısal eşikler (sözleşme bantları) değişmez
    bounds = [(lo, hi) for _cid, _lbl, lo, hi in EAQI_CATEGORIES]
    assert bounds == [
        (0.0, 20.0), (20.0, 40.0), (40.0, 60.0),
        (60.0, 80.0), (80.0, 100.0), (100.0, None),
    ]


def test_eaqi_category_labels_used_consistently():
    """Endpoint'lerin döndürdüğü kategori etiketleri kanonik tablodan gelir."""
    from app.services.lifestyle import EAQI_CATEGORIES, eaqi_category

    canonical = {
        category_id: label for category_id, label, _lo, _hi in EAQI_CATEGORIES
    }
    # EAQI 53 (mock canlı değeri) → moderate/Orta
    assert eaqi_category(53.0) == ("moderate", canonical["moderate"])
    # Bant sınırları: 20 → fair, 40 → moderate, 100 → extremely_poor
    assert eaqi_category(20.0)[0] == "fair"
    assert eaqi_category(40.0)[0] == "moderate"
    assert eaqi_category(100.0)[0] == "extremely_poor"


# ── EEA uyumu ──────────────────────────────────────────────────────


def test_outdoor_warnings_follow_eea_general_population_texts():
    """Dış ortam uyarıları EEA genel nüfus önerileriyle çelişmez."""
    from app.services.lifestyle import _OUTDOOR_WARNINGS

    for category in ("good", "fair"):
        assert "keyfini çıkarın" in _OUTDOOR_WARNINGS[category]
    # Orta: olağan etkinlikler sürer; hassas kişi notu EEA hassas nüfus
    # önerisinden gelir (frontend healthEea.ts ile aynı aile)
    assert "devam edebilirsiniz" in _OUTDOOR_WARNINGS["moderate"]
    assert "hassas" in _OUTDOOR_WARNINGS["moderate"].lower()
    # Kötü+: belirti temelli azaltma önerisi (EEA)
    assert "azaltmayı düşünün" in _OUTDOOR_WARNINGS["poor"]
    assert "azaltmayı düşünün" in _OUTDOOR_WARNINGS["very_poor"]
    # Aşırı kötü: genel nüfus için azaltma yönergesi (EEA)
    assert "azaltın" in _OUTDOOR_WARNINGS["extremely_poor"]
    # EEA'nın önermediği ifadeler yok (içeride kalın / kesin kısıtlama)
    for text in _OUTDOOR_WARNINGS.values():
        assert "içeride kalın" not in text
        assert "kısıtlamalı" not in text
        assert "kaçının" not in text


def _region_air_payload(eaqi: float, grid_lat: float, grid_lon: float) -> dict[str, Any]:
    times = _hours(24)
    n = len(times)
    return {
        "latitude": grid_lat,
        "longitude": grid_lon,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {"time": "iso8601", "european_aqi": "EAQI"},
        "current": {
            "time": CURRENT_TIME, "interval": 3600,
            "pm2_5": 20.0, "pm10": 30.0, "nitrogen_dioxide": 10.0,
            "sulphur_dioxide": 5.0, "carbon_monoxide": 300.0,
            "ozone": 35.0, "european_aqi": eaqi,
        },
        "hourly_units": {"time": "iso8601"},
        "hourly": {
            "time": times,
            "pm2_5": [20.0] * n, "pm10": [30.0] * n,
            "nitrogen_dioxide": [10.0] * n, "sulphur_dioxide": [5.0] * n,
            "carbon_monoxide": [300.0] * n, "ozone": [35.0] * n,
            "european_aqi": [eaqi] * n,
        },
    }


def _region_weather_payload() -> dict[str, Any]:
    return {
        "latitude": 41.2,
        "longitude": 32.6,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {"time": "iso8601"},
        "current": {
            "time": CURRENT_TIME, "interval": 900,
            "temperature_2m": 4.0, "apparent_temperature": 1.0,
            "relative_humidity_2m": 80.0, "wind_speed_10m": 5.0,
            "wind_direction_10m": 250.0, "precipitation": 0.0,
        },
    }


# İlçe enlemlerine göre farklı EAQI değerleri ve Open-Meteo grid hücreleri
# (uydurma yok: değerler mock kaynağından gelir). Merkez ve Safranbolu
# aynı grid hücresine düşecek şekilde ayarlanmıştır.
_REGION_DATA = {
    41.20488: {"eaqi": 25.0, "grid": (41.2, 32.6)},   # Karabük Merkez — fair
    41.25083: {"eaqi": 25.0, "grid": (41.2, 32.6)},   # Safranbolu — aynı hücre
    41.19962: {"eaqi": 45.0, "grid": (41.2, 32.3)},   # Yenice — moderate
    40.94298: {"eaqi": 65.0, "grid": (40.9, 32.5)},   # Eskipazar — poor
    41.42289: {"eaqi": 15.0, "grid": (41.4, 33.0)},   # Eflani — good
    41.07661: {"eaqi": 35.0, "grid": (41.1, 32.9)},   # Ovacık — fair
}


def _region_handler(request: httpx.Request) -> httpx.Response:
    lat = float(request.url.params["latitude"])
    if "air-quality" in str(request.url.host):
        info = _REGION_DATA[lat]
        return httpx.Response(
            200, json=_region_air_payload(info["eaqi"], *info["grid"])
        )
    return httpx.Response(200, json=_region_weather_payload())


def _override_regions(handler):
    async def _generator():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, base_url="https://test.local") as client:
            yield RegionComparisonService(client)

    app.dependency_overrides[get_region_service] = _generator


# ── GET /api/regions/compare ──────────────────────────────────────


def test_regions_compare_six_districts():
    _override_regions(_region_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/regions/compare")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["usedFallback"] is False

    data = body["data"]
    regions = data["regions"]
    assert len(regions) == 6
    assert {r["nameTr"] for r in regions} == {
        "Karabük Merkez", "Safranbolu", "Yenice", "Eskipazar", "Eflani", "Ovacık",
    }
    by_name = {r["nameTr"]: r for r in regions}
    # Değerler mock kaynağından geldiği gibi (uydurma yok)
    assert by_name["Karabük Merkez"]["current"]["eaqi"] == 25.0
    assert by_name["Eskipazar"]["current"]["eaqi"] == 65.0
    assert by_name["Karabük Merkez"]["eaqiCategoryId"] == "fair"
    assert by_name["Eskipazar"]["eaqiCategoryId"] == "poor"
    assert by_name["Eflani"]["eaqiCategoryId"] == "good"
    # Aynı model hücresi paylaşımı belirtilir
    assert by_name["Karabük Merkez"]["sameGridWith"] == ["Safranbolu"]
    assert by_name["Safranbolu"]["sameGridWith"] == ["Karabük Merkez"]
    assert by_name["Yenice"]["sameGridWith"] == []
    # Model verisi olduğu belirtilir, istasyon ölçümü gibi sunulmaz
    assert "model" in data["noteTr"].lower()
    assert all(r["dataAvailable"] for r in regions)
    assert by_name["Yenice"]["weather"]["temperature"] == 4.0
    # v2: ilçe meteoroloji özeti nemi de taşır (canlı Open-Meteo verisinden)
    assert by_name["Yenice"]["weather"]["humidity"] == 80.0


def test_regions_unavailable_data_marked():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_regions(timeout_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/regions/compare")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["regions"]) == 6
    assert all(not r["dataAvailable"] for r in data["regions"])
    assert all(r["current"] is None for r in data["regions"])  # değer uydurulmaz
    assert "alınamadı" in data["noteTr"]
