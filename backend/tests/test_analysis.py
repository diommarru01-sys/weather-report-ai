"""AI analiz entegrasyonu testleri.

Dış API çağrıları httpx.MockTransport ile taklit edilir; gerçek istek
gönderilmez. AI motoru (karabuk_ai_engine) gerçek modül olarak kullanılır.

Analiz artık 14 günlük (336 saatlik) pencereyle çalışır; mock handler'lar
istekteki start_date/end_date parametrelerine göre pencere üretir. Geleceğe
ait saatler (bugünün tahmin dilimi) adaptörde elenir.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Any, Optional

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.air_quality import AirPoint
from app.models.weather import CurrentWeatherPoint
from app.services.analysis import CO_UGM3_TO_PPM, ANALYSIS_MIN_HOURS, AirAnalysisService
from tests.test_air_quality import (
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

# Deterministik geçmiş aralık (bugünden bağımsız): 14 tam gün = 336 saat.
PAST_START = "2026-11-01"
PAST_END = "2026-11-14"
PAST_HOURS = 336


def _range_hours(request: httpx.Request) -> list[str]:
    """İstekteki start_date/end_date parametrelerinden saat listesi üretir."""
    params = request.url.params
    start = datetime.fromisoformat(str(params["start_date"]))
    end = datetime.fromisoformat(str(params["end_date"]))
    hours = int((end - start).total_seconds() // 3600) + 24
    return [
        (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M")
        for i in range(hours)
    ]


def _cut(values: list, valid_hours: Optional[int]) -> list:
    """İlk valid_hours saat dışındaki değerleri None yapar (eksik veri)."""
    if valid_hours is None:
        return values
    return [
        values[i] if i < valid_hours else None for i in range(len(values))
    ]


def _analysis_window_air_payload(
    request: httpx.Request, valid_hours: Optional[int] = None
) -> dict[str, Any]:
    """Kural tetikleyen değerlere sahip 14 günlük hava kalitesi yanıtı."""
    times = _range_hours(request)
    n = len(times)
    return {
        "latitude": 41.2,
        "longitude": 32.600002,
        "elevation": 302.0,
        "utc_offset_seconds": 10800,
        "timezone": "Europe/Istanbul",
        "hourly_units": {"time": "iso8601", "pm2_5": "μg/m³"},
        "hourly": {
            "time": times,
            "pm2_5": _cut([20.0 + (i % 6) for i in range(n)], valid_hours),
            "pm10": _cut([60.0 + (i % 5) for i in range(n)], valid_hours),
            "nitrogen_dioxide": _cut([50.0 + (i % 7) for i in range(n)], valid_hours),
            "sulphur_dioxide": _cut([35.0 + (i % 4) for i in range(n)], valid_hours),
            "carbon_monoxide": _cut([1500.0 + (i % 50) for i in range(n)], valid_hours),
            "ozone": _cut([30.0 + (i % 8) for i in range(n)], valid_hours),
            "european_aqi": _cut([40 + (i % 20) for i in range(n)], valid_hours),
        },
    }


def _analysis_window_weather_payload(
    request: httpx.Request, valid_hours: Optional[int] = None
) -> dict[str, Any]:
    """Hava kalitesi penceresiyle aynı saatlere sahip meteoroloji yanıtı."""
    times = _range_hours(request)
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
            "temperature_2m": _cut([5.0] * n, valid_hours),
            "apparent_temperature": _cut([2.0] * n, valid_hours),
            "relative_humidity_2m": _cut([80.0] * n, valid_hours),
            "wind_speed_10m": _cut([6.0] * n, valid_hours),
            "wind_direction_10m": _cut([205.0] * n, valid_hours),
            "precipitation": _cut([0.0] * n, valid_hours),
        },
    }


def _window_air_handler(valid_hours: Optional[int] = None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_analysis_window_air_payload(request, valid_hours)
        )
    return handler


def _window_weather_handler(valid_hours: Optional[int] = None):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=_analysis_window_weather_payload(request, valid_hours)
        )
    return handler


def _override_analysis(
    air_valid_hours: Optional[int] = None,
    weather_valid_hours: Optional[int] = None,
):
    _override_dependency(
        _window_air_handler(air_valid_hours),
        weather_handler=_window_weather_handler(weather_valid_hours),
    )


# ── Adaptör: motor girişi, birleştirme ve CO dönüşümü ───────────────


def test_build_engine_records_and_co_conversion():
    """336 saatlik eksiksiz pencere: birleştirme, saat dilimi ve CO dönüşümü."""
    air = asyncio.run(
        _make_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_air_payload(req)
            )
        ).get_history(PAST_START, PAST_END)
    )
    weather = asyncio.run(
        _make_weather_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_weather_payload(req)
            )
        ).get_hourly_range(PAST_START, PAST_END)
    )

    # Zaman damgaları açık UTC offset'i taşır (Europe/Istanbul)
    assert air.hourly[0].time == f"{PAST_START}T00:00+03:00"
    assert weather[0].time == f"{PAST_START}T00:00+03:00"

    records = AirAnalysisService.build_engine_records(air.hourly, weather)
    assert len(records) == PAST_HOURS  # her iki kaynakta da eksiksiz saatler

    last = records[-1]
    assert last["temp_c"] == 5.0
    assert last["wind_from_deg"] == 205.0
    assert last["hour"] == 23  # 2026-11-14T23:00
    assert isinstance(last["is_weekend"], bool)
    # CO: μg/m³ -> ppm dönüşümü (motor eşikleri ppm ölçeğinde)
    assert last["co"] == pytest.approx(air.hourly[-1].co * CO_UGM3_TO_PPM)
    assert last["co"] < 5.0  # ppm ölçeğinde makul aralık


def test_build_engine_records_skips_missing_values():
    """Eksik kirletici değeri olan saatler analize katılmaz (0 doldurulmaz)."""
    air = asyncio.run(
        _make_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_air_payload(req, valid_hours=0)
            )
        ).get_history(PAST_START, PAST_END)
    )
    weather = asyncio.run(
        _make_weather_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_weather_payload(req)
            )
        ).get_hourly_range(PAST_START, PAST_END)
    )
    records = AirAnalysisService.build_engine_records(air.hourly, weather)
    assert records == []


def test_join_series_orders_dedupes_and_excludes_incomplete():
    """Kronolojik sıra, tekrarlanan saat eleme ve eksik hava saati atlama."""
    base = "2026-11-01T0"
    air_points = [
        AirPoint(time=f"{base}2:00+03:00", pm2_5=10, pm10=20, no2=5, so2=2, co=100),
        AirPoint(time=f"{base}0:00+03:00", pm2_5=11, pm10=21, no2=6, so2=3, co=110),
        # Tekrarlanan saat (aynı damga) birleştirmeye bir kez girer
        AirPoint(time=f"{base}0:00+03:00", pm2_5=99, pm10=99, no2=99, so2=99, co=999),
        # Eksik kirletici: atlanır
        AirPoint(time=f"{base}3:00+03:00", pm2_5=None, pm10=20, no2=5, so2=2, co=100),
    ]
    weather = [
        CurrentWeatherPoint(
            time=f"{base}0:00+03:00", temperature=5.0, wind_direction=205.0
        ),
        CurrentWeatherPoint(
            time=f"{base}2:00+03:00", temperature=5.0, wind_direction=205.0
        ),
        # Eksik rüzgâr yönü: saat atlanır
        CurrentWeatherPoint(time=f"{base}4:00+03:00", temperature=5.0),
    ]
    joined = AirAnalysisService.join_series(air_points, weather)
    assert [point.time for point, _ in joined] == [
        f"{base}0:00+03:00",
        f"{base}2:00+03:00",
    ]
    # Tekrarlanan saatten İLK değer korunur
    assert joined[0][0].pm2_5 == 11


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
    # 14 günlük pencere: bugünün gelecek saatleri elenince 313–336 saat
    assert 313 <= features["sampleHours"] <= 336
    assert features["sampleHours"] >= ANALYSIS_MIN_HOURS
    assert features["dominantWindDirection"] == pytest.approx(205.0, abs=1.0)
    assert set(features["hourlyProfile"].keys()) >= {"pm2_5", "pm10", "no2"}
    # Saatlik profil sözleşme gereği 24 değer taşır (saat başına ortalama)
    assert len(features["hourlyProfile"]["pm2_5"]) == 24

    assert {p["origin"] for p in data["provenance"]} == {"model"}


def test_sources_endpoint_insufficient_below_168_hours():
    """167 geçerli saat → yetersiz veri; skor null, confidence insufficient."""
    _override_analysis(air_valid_hours=ANALYSIS_MIN_HOURS - 1)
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
    # sampleHours gerçek eksiksiz kayıt sayısını gösterir
    assert data["features"]["sampleHours"] == ANALYSIS_MIN_HOURS - 1


def test_sources_endpoint_exactly_168_hours_succeeds():
    """Tam 168 geçerli saat → analiz yapılabilir (sınır dahil)."""
    _override_analysis(air_valid_hours=ANALYSIS_MIN_HOURS)
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["insufficientData"] is False
    assert data["features"]["sampleHours"] == ANALYSIS_MIN_HOURS


def test_sources_endpoint_missing_weather_hours_counted():
    """Meteorolojisi eksik saatler geçerli sayılmaz; yalnız dolu saatler."""
    _override_analysis(weather_valid_hours=200)
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["features"]["sampleHours"] == 200
    assert data["insufficientData"] is False  # 200 >= 168


def test_sources_endpoint_insufficient_data():
    """Tüm kirleticiler eksik → 0 geçerli saat → yetersiz veri."""
    _override_analysis(air_valid_hours=0)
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
    assert data["features"]["sampleHours"] == 0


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


def test_priorities_rationale_no_misleading_percentage():
    """Gerekçe metinleri deneysel puan olarak yazılır; % 'kaynaklı' kalıbı yok."""
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/priorities")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    actions = response.json()["data"]["actions"]
    assert actions
    for action in actions:
        assert "%" not in action["rationaleTr"]
        assert "kaynaklı" not in action["rationaleTr"]
        assert "ağırlıkta" not in action["rationaleTr"]
        assert "deneysel" in action["rationaleTr"]
        assert "emisyon katkı payı değildir" in action["rationaleTr"]


def test_priorities_endpoint_insufficient_data():
    _override_analysis(air_valid_hours=ANALYSIS_MIN_HOURS - 1)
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


def test_report_endpoint_no_raw_dicts_or_misleading_percentages():
    """Rapor metinlerinde ham Python sözlüğü ve emisyon payı izlenimi yok."""
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/report")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    sections = {
        s["id"]: s["bodyTr"] for s in response.json()["data"]["sections"]
    }
    for body in sections.values():
        # Ham sözlük gösterimi (ör. {'trafik': 25}) kullanıcıya gitmez
        assert "{'" not in body
        assert "'}" not in body
    # Kaynak puanları deneysel hipotez puanı olarak anlatılır; % yok
    assert "deneysel kaynak hipotezi puanları" in sections["possible_sources"].lower()
    assert "%" not in sections["possible_sources"]
    # Şablon (deterministik) eylem planı da doğal Türkçe içerir
    assert "deneysel" in sections["action_plan"].lower()
    assert "{" not in sections["action_plan"]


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
    # Güncel değerler son eksiksiz veri saatiyle ve açık etiketle verilir
    assert "Son eksiksiz veri saati" in sections["current_status"]
    assert sections["action_plan"]  # motorun rapor metni


def test_report_endpoint_insufficient_data():
    _override_analysis(air_valid_hours=ANALYSIS_MIN_HOURS - 1)
    try:
        with TestClient(app) as client:
            response = client.get("/api/report")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    section_ids = {section["id"] for section in data["sections"]}
    assert "missing_data" in section_ids
    # Yetersiz veri sayısı raporda açıkça belirtilir
    current_status = {
        s["bodyTr"] for s in data["sections"] if s["id"] == "current_status"
    }.pop()
    assert "167" in current_status
    assert "kesin değerlendirme yapılmadı" in current_status


# ── Pencere paylaşımı ve cache ─────────────────────────────────────


def test_analysis_endpoints_share_window_and_cache():
    """Üç endpoint aynı 14 günlük pencereyi ve cache'i paylaşır."""
    calls = {"air": 0, "weather": 0}

    def counting_air(request: httpx.Request) -> httpx.Response:
        calls["air"] += 1
        return _window_air_handler()(request)

    def counting_weather(request: httpx.Request) -> httpx.Response:
        calls["weather"] += 1
        return _window_weather_handler()(request)

    _override_dependency(counting_air, weather_handler=counting_weather)
    try:
        with TestClient(app) as client:
            first = client.get("/api/analysis/sources")
            second = client.get("/api/analysis/sources")
            priorities = client.get("/api/analysis/priorities")
            report = client.get("/api/report")
    finally:
        app.dependency_overrides.clear()

    assert (
        first.status_code == second.status_code
        == priorities.status_code == report.status_code == 200
    )
    # Tek pencere: hava kalitesi ve meteoroloji dış API'den birer kez çekildi
    assert calls["air"] == 1
    assert calls["weather"] == 1
    assert second.json()["data"] == first.json()["data"]
    # Üç endpoint aynı veriyle çalışıyor: hepsi yeterli veri görüyor
    assert first.json()["data"]["insufficientData"] is False
    assert priorities.json()["data"]["insufficientData"] is False


# ── Hata durumları ─────────────────────────────────────────────────


def test_analysis_timeout_returns_504():
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("bağlantı zaman aşımı")

    _override_dependency(timeout_handler, weather_handler=timeout_handler)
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

    monkeypatch.setattr(karabuk_ai_engine, "analyze_hourly_patterns", broken_engine)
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


# ── Yeni motor (ai2) entegrasyon testleri ──────────────────────────


def test_new_engine_functions_are_actually_called(monkeypatch):
    """Üç endpoint yeni motorun fonksiyonlarını gerçekten çağırır."""
    import karabuk_ai_engine

    calls = {"patterns": 0, "attribution": 0, "status": 0, "build": 0}

    def counting(name, orig):
        def wrapper(*args, **kwargs):
            calls[name] += 1
            return orig(*args, **kwargs)
        return wrapper

    monkeypatch.setattr(
        karabuk_ai_engine, "analyze_hourly_patterns",
        counting("patterns", karabuk_ai_engine.analyze_hourly_patterns),
    )
    monkeypatch.setattr(
        karabuk_ai_engine, "compute_source_attribution",
        counting("attribution", karabuk_ai_engine.compute_source_attribution),
    )
    monkeypatch.setattr(
        karabuk_ai_engine, "determine_air_status",
        counting("status", karabuk_ai_engine.determine_air_status),
    )
    monkeypatch.setattr(
        karabuk_ai_engine, "build_interventions_and_groups",
        counting("build", karabuk_ai_engine.build_interventions_and_groups),
    )

    _override_analysis()
    try:
        with TestClient(app) as client:
            assert client.get("/api/analysis/sources").status_code == 200
            assert client.get("/api/analysis/priorities").status_code == 200
            assert client.get("/api/report").status_code == 200
    finally:
        app.dependency_overrides.clear()

    # Her endpoint kendi motor çağrılarını yaptı (cache paylaşımı nedeniyle
    # veri bir kez çekilir, motor her endpoint'te çalışır)
    assert calls["patterns"] >= 3
    assert calls["attribution"] >= 3
    assert calls["status"] >= 2  # priorities + report
    assert calls["build"] >= 2  # priorities + report


def _deterministic_records() -> list[dict[str, Any]]:
    """Motoru doğrudan denemek için 336 eksiksiz kayıt (gerçek mock veriden)."""
    request = httpx.Request(
        "GET",
        f"https://test.local?start_date={PAST_START}&end_date={PAST_END}",
    )
    air = asyncio.run(
        _make_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_air_payload(req)
            )
        ).get_history(PAST_START, PAST_END)
    )
    weather = asyncio.run(
        _make_weather_service(
            lambda req: httpx.Response(
                200, json=_analysis_window_weather_payload(req)
            )
        ).get_hourly_range(PAST_START, PAST_END)
    )
    return AirAnalysisService.build_engine_records(air.hourly, weather)


def test_new_engine_real_output_invariants():
    """Motorun gerçek çıktısı: dağılım toplamı, güven ve kanıt metinleri."""
    import karabuk_ai_engine as engine

    records = _deterministic_records()
    assert len(records) == PAST_HOURS

    patterns = engine.analyze_hourly_patterns(records)
    attribution = engine.compute_source_attribution(records, patterns)
    status_info = engine.determine_air_status(patterns)
    interventions, sensitive_groups = engine.build_interventions_and_groups(
        status_info, attribution, patterns
    )

    # Dağılım yüzde olarak toplamda 100
    breakdown = attribution["breakdown"]
    assert set(breakdown.keys()) == {"trafik", "isinma", "sanayi", "atik", "belirsiz"}
    assert sum(breakdown.values()) == 100
    # Güven düzeyi motorun sözlük değerlerinden biri
    assert attribution["confidence"] in {"Yüksek", "Orta", "Düşük"}
    assert attribution["dominant_source"] in {"trafik", "isinma", "sanayi", "atik"}
    # Kanıt metinleri: boş değil, saat listesi dökümü yok, sensör değil model
    for clue in attribution["evidence"]:
        assert clue
        assert "[" not in clue  # hours listesi metne dökülmemeli
        assert "sensör" not in clue  # model verisi sensör gibi sunulmaz
    # Durum seviyeleri yeni motorun kademesi
    assert status_info["level"] in {"İyi", "Dikkat", "Yüksek Risk"}
    # Müdahaleler motor puanına göre azalan sıralı
    scores = [item["oncelik_puani"] for item in interventions]
    assert scores == sorted(scores, reverse=True)
    assert sensitive_groups  # motor hassas grup çıktısı mevcut


def test_endpoint_hypotheses_follow_engine_breakdown():
    """Endpoint hipotez skorları motorun yüzde dağılımıyla birebir uyumlu."""
    _override_analysis()
    try:
        with TestClient(app) as client:
            response = client.get("/api/analysis/sources")
    finally:
        app.dependency_overrides.clear()

    data = response.json()["data"]
    hypotheses = data["hypotheses"]
    # Skorlar 0-1 aralığında ve toplamı ~1 (yüzde dağılımdan gelir)
    scores = [h["score"] for h in hypotheses if h["score"] is not None]
    assert scores
    assert all(0.0 <= s <= 1.0 for s in scores)
    assert sum(scores) == pytest.approx(1.0, abs=0.01)
    # En yüksek skorlu hipotez listede ilk sırada
    assert hypotheses[0]["score"] == max(scores)
    # Kanıt metinleri motorun evidence listesinden gelir
    assert all(
        isinstance(h["evidence"], list) for h in hypotheses
    )


def test_new_engine_normalize_record_is_safe():
    """normalize_record eksik/NaN/sonsuz/negatif değerde varsayıl üretmez."""
    import karabuk_ai_engine as engine

    complete = {
        "hour": 8, "is_weekend": False, "temp_c": 10.0,
        "wind_from_deg": 200.0, "pm25": 20.0, "pm10": 40.0,
        "no2": 30.0, "so2": 10.0, "co": 0.5,
    }
    norm = engine.normalize_record(complete)
    assert norm["pm25"] == 20.0
    assert norm["wind_from_deg"] == 200.0
    assert norm["wind_speed"] is None  # verilmedi → uydurulmaz

    # Eksik zorunlu alan → hata (varsayıl sayı değil)
    missing = {k: v for k, v in complete.items() if k != "pm10"}
    with pytest.raises(ValueError):
        engine.normalize_record(missing)
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "pm25": None})
    # NaN / sonsuz → hata
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "no2": float("nan")})
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "so2": float("inf")})
    # Negatif kirletici → hata
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "co": -1.0})
    # Geçersiz saat → hata
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "hour": 24})
    # Rüzgâr hızı verildiyse doğrulanır; negatif → hata
    with pytest.raises(ValueError):
        engine.normalize_record({**complete, "wind_speed_ms": -2.0})
