"""AI analiz entegrasyonu testleri.

Dış API çağrıları httpx.MockTransport ile taklit edilir; gerçek istek
gönderilmez. AI motoru (karabuk_ai_engine) gerçek modül olarak kullanılır.
"""

import asyncio
from typing import Any, Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.analysis import CO_UGM3_TO_PPM, AirAnalysisService
from tests.test_air_quality import (
    CURRENT_TIME,
    HOURLY_COUNT,
    _hours,
    _make_service,
    _make_weather_service,
    _override_dependency,
)

CONTRACT_SOURCE_KEYS = {
    "contractVersion", "generatedAt", "disclaimerTr", "insufficientData",
    "hypotheses", "features", "quality", "provenance",
}
CONTRACT_ACTION_KEYS = {
    "id", "titleTr", "relatedSource", "horizon", "evidenceStrength",
    "environmentalBenefitPotential", "urgency", "feasibility",
    "priorityScore", "rationaleTr", "benefitNoteTr",
}
CONTRACT_REPORT_KEYS = {
    "contractVersion", "generatedAt", "sections", "generator",
    "numbersVerified", "disclaimerTr",
}
SOURCE_IDS = {"traffic", "heating", "industry", "waste", "unknown"}


def _analysis_air_payload() -> dict[str, Any]:
    """Kural tetikleyen değerlere sahip hava kalitesi yanıtı (μg/m³)."""
    times = _hours(HOURLY_COUNT)
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.600002,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {"time": "iso8601", "pm2_5": "μg/m³"},
        "current": {
            "time": CURRENT_TIME,
            "interval": 3600,
            "pm2_5": 38.4, "pm10": 64.0, "nitrogen_dioxide": 55.0,
            "sulphur_dioxide": 38.0, "carbon_monoxide": 1650.0,
            "ozone": 42.0, "european_aqi": 53,
        },
        "hourly_units": {"time": "iso8601", "pm2_5": "μg/m³"},
        "hourly": {
            "time": times,
            "pm2_5": [20.0 + (i % 6) for i in range(n)],
            "pm10": [60.0 + (i % 5) for i in range(n)],
            "nitrogen_dioxide": [50.0 + (i % 7) for i in range(n)],
            "sulphur_dioxide": [35.0 + (i % 4) for i in range(n)],
            "carbon_monoxide": [1500.0 + i * 10 for i in range(n)],
            "ozone": [30.0 + (i % 8) for i in range(n)],
            "european_aqi": [40 + (i % 20) for i in range(n)],
        },
    }


def _analysis_weather_payload() -> dict[str, Any]:
    """Hava kalitesi penceresiyle aynı saatlere sahip meteoroloji yanıtı."""
    times = _hours(HOURLY_COUNT)
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.6,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "current_units": {"time": "iso8601"},
        "current": {"time": CURRENT_TIME, "temperature_2m": 5.0},
        "hourly_units": {"time": "iso8601"},
        "hourly": {
            "time": times,
            "temperature_2m": [5.0] * n,
            "apparent_temperature": [2.0] * n,
            "relative_humidity_2m": [80.0] * n,
            "wind_speed_10m": [6.0] * n,
            "wind_direction_10m": [205.0] * n,  # sanayi yönü (200±45)
            "precipitation": [0.0] * n,
        },
    }


def _air_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=_analysis_air_payload())


def _weather_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=_analysis_weather_payload())


def _override_analysis(weather_handler: Callable | None = None):
    _override_dependency(_air_handler, weather_handler=weather_handler or _weather_handler)


# ── Adaptör: motor girişi ve CO birim dönüşümü ─────────────────────


def test_build_engine_records_and_co_conversion():
    air = asyncio.run(_make_service(_air_handler).get_current())
    weather = asyncio.run(_make_weather_service(_weather_handler).get_hourly())

    records = AirAnalysisService.build_engine_records(air, weather)

    assert len(records) == 24  # her iki kaynakta da eksiksiz saatler
    last = records[-1]
    assert last["temp_c"] == 5.0
    assert last["wind_from_deg"] == 205.0
    assert last["hour"] == 18
    assert isinstance(last["is_weekend"], bool)
    # CO: μg/m³ -> ppm dönüşümü (motor eşikleri ppm ölçeğinde)
    assert last["co"] == pytest.approx(air.last_24h[-1].co * CO_UGM3_TO_PPM)
    assert last["co"] < 5.0  # ppm ölçeğinde makul aralık


def test_build_engine_records_skips_missing_values():
    """Eksik kirletici değeri olan saatler analize katılmaz (0 doldurulmaz)."""
    payload = _analysis_air_payload()
    for field in ("pm10", "no2", "so2", "co"):
        payload["hourly"][field] = [None] * HOURLY_COUNT

    air = asyncio.run(
        _make_service(lambda request: httpx.Response(200, json=payload)).get_current()
    )
    weather = asyncio.run(_make_weather_service(_weather_handler).get_hourly())

    records = AirAnalysisService.build_engine_records(air, weather)
    assert records == []


# ── GET /api/analysis/sources ──────────────────────────────────────


def test_sources_endpoint_success_and_contract():
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["error"] is None

    data = body["data"]
    assert set(data.keys()) == CONTRACT_SOURCE_KEYS
    assert data["contractVersion"] == "0.1.0"
    assert data["insufficientData"] is False
    assert data["disclaimerTr"]  # emisyon katkı payı olmadığı belirtilir

    hypotheses = data["hypotheses"]
    assert {h["id"] for h in hypotheses} == SOURCE_IDS
    for hypothesis in hypotheses:
        assert hypothesis["score"] is None or 0.0 <= hypothesis["score"] <= 1.0
        assert hypothesis["confidence"] in {"insufficient", "low", "medium", "high"}
        assert isinstance(hypothesis["evidence"], list)
        assert isinstance(hypothesis["missingDataTr"], list)

    features = data["features"]
    assert features["sampleHours"] == 24
    assert features["dominantWindDirection"] == pytest.approx(205.0, abs=1.0)
    assert set(features["hourlyProfile"].keys()) >= {"pm2_5", "pm10", "no2"}

    assert {p["origin"] for p in data["provenance"]} == {"model"}


def test_sources_endpoint_insufficient_data():
    payload = _analysis_air_payload()
    for field in ("pm2_5", "pm10", "no2", "so2", "co"):
        payload["hourly"][field] = [None] * HOURLY_COUNT

    _override_analysis()
    _override_dependency(
        lambda request: httpx.Response(200, json=payload),
        weather_handler=_weather_handler,
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["insufficientData"] is True
    assert all(h["score"] is None for h in data["hypotheses"])
    assert all(h["confidence"] == "insufficient" for h in data["hypotheses"])


# ── GET /api/analysis/priorities ───────────────────────────────────


def test_priorities_endpoint_success_and_contract():
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/priorities")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True

    data = body["data"]
    assert set(data.keys()) == {
        "contractVersion", "generatedAt", "actions", "insufficientData", "provenance",
    }
    assert data["insufficientData"] is False

    actions = data["actions"]
    assert actions, "motor en az bir müdahale kartı üretmeli"
    scores = [a["priorityScore"] for a in actions]
    assert scores == sorted(scores, reverse=True)  # öncelik sırasına göre
    for action in actions:
        assert set(action.keys()) == CONTRACT_ACTION_KEYS
        assert action["relatedSource"] in SOURCE_IDS
        assert action["horizon"] in {"immediate", "long_term"}
        for key in ("evidenceStrength", "environmentalBenefitPotential",
                    "urgency", "feasibility", "priorityScore"):
            assert 0.0 <= action[key] <= 1.0
        assert action["rationaleTr"]
        assert "potansiyel" in action["benefitNoteTr"]  # kesin vaat yok


def test_priorities_endpoint_insufficient_data():
    payload = _analysis_air_payload()
    for field in ("pm2_5", "pm10", "no2", "so2", "co"):
        payload["hourly"][field] = [None] * HOURLY_COUNT

    _override_dependency(
        lambda request: httpx.Response(200, json=payload),
        weather_handler=_weather_handler,
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/priorities")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["insufficientData"] is True
    assert data["actions"] == []


# ── GET /api/report ────────────────────────────────────────────────


def test_report_endpoint_success_and_contract():
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/report")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True

    data = body["data"]
    assert set(data.keys()) == CONTRACT_REPORT_KEYS
    assert data["generator"] == "template"  # GEMINI_API_KEY yok
    assert data["numbersVerified"] is True
    assert data["disclaimerTr"]

    sections = {section["id"]: section["bodyTr"] for section in data["sections"]}
    assert set(sections.keys()) <= {
        "current_status", "possible_sources", "evidence", "uncertainties",
        "priority_actions", "missing_data", "action_plan",
    }
    assert "model" in sections["current_status"]  # model verisi olduğu belirtilir
    assert "Karabük" in sections["current_status"]
    assert sections["action_plan"]  # motorun rapor metni


def test_report_endpoint_insufficient_data():
    payload = _analysis_air_payload()
    for field in ("pm2_5", "pm10", "no2", "so2", "co"):
        payload["hourly"][field] = [None] * HOURLY_COUNT

    _override_dependency(
        lambda request: httpx.Response(200, json=payload),
        weather_handler=_weather_handler,
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/report")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    section_ids = {section["id"] for section in data["sections"]}
    assert "missing_data" in section_ids


# ── Hata durumları ─────────────────────────────────────────────────


def test_analysis_timeout_returns_504():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(timeout_handler, weather_handler=_weather_handler)
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 504
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_engine_error_returns_500(monkeypatch):
    import karabuk_ai_engine

    def broken_engine(records):
        raise RuntimeError("motor içi hata")

    monkeypatch.setattr(karabuk_ai_engine, "analyze_pollution", broken_engine)
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    body = response.json()
    assert body["ok"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "INTERNAL"
    assert body["error"]["messageTr"]
